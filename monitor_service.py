"""
Telegram Channel Monitor — Service layer.

Runs two async clients in one event loop:
  1. Telethon — subscribes to target channels and watches for phrases.
  2. Aiogram 2.x — simple notification bot (/start, /help, /status).
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from html import escape
from typing import Callable, List, Optional

from aiogram import Bot, Dispatcher, types
from telethon import TelegramClient, events
from telethon.errors import (
    PhoneCodeEmptyError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    SessionPasswordNeededError,
)

import config as app_config


# Global reference to the code input screen (set by main.py)
_code_input_screen: Optional["CodeInputScreen"] = None


def set_code_input_screen(screen) -> None:
    global _code_input_screen
    _code_input_screen = screen


# ── Helpers ──────────────────────────────────────────────────────────────────

def _timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _truncate(text: str, length: int = 250) -> str:
    return text[:length] + ("\u2026" if len(text) > length else "")


# ── MonitorService ───────────────────────────────────────────────────────────

class MonitorService:
    """Coordinates Telethon reader and Aiogram notifier."""

    def __init__(self) -> None:
        self.telethon_client: Optional[TelegramClient] = None
        self.bot: Optional[Bot] = None
        self.dp: Optional[Dispatcher] = None
        self.is_running = False
        saved_chat_id = self._config().get("notify_chat_id")
        self.notify_chat_id: Optional[int] = int(saved_chat_id) if saved_chat_id else None

        # Callbacks set by the UI layer
        self._on_log: Optional[Callable[[str], None]] = None
        self._on_status: Optional[Callable[[str, bool], None]] = None

        # Internal state
        self.log_messages: List[str] = []
        self._tasks: set[asyncio.Task] = set()
        self._stopping = False
        self._telethon_ready = False
        self._bot_ready = False

        # Verification code support
        self._verification_code: Optional[str] = None
        self._verification_event: Optional[asyncio.Event] = None
        self._event_loop: Optional[asyncio.AbstractEventLoop] = None

    # ── Callbacks ──────────────────────────────────────────────────────────

    def set_callbacks(
        self,
        on_log: Callable[[str], None],
        on_status: Callable[[str, bool], None],
    ) -> None:
        self._on_log = on_log
        self._on_status = on_status

    # ── Logging & status ───────────────────────────────────────────────────

    def log(self, message: str) -> None:
        entry = f"[{_timestamp()}] {message}"
        self.log_messages.append(entry)
        if len(self.log_messages) > 500:
            self.log_messages = self.log_messages[-500:]
        try:
            app_config.DATA_DIR.mkdir(parents=True, exist_ok=True)
            with app_config.LOG_FILE.open("a", encoding="utf-8") as log_file:
                log_file.write(entry + "\n")
        except OSError:
            pass
        if self._on_log:
            self._on_log(entry)

    def set_status(self, status: str, running: bool) -> None:
        self.is_running = running
        if self._on_status:
            self._on_status(status, running)

    # ── Configuration ──────────────────────────────────────────────────────

    def _config(self) -> dict:
        return app_config.load_config()

    def validate(self) -> tuple[bool, str]:
        cfg = self._config()
        missing = [
            name
            for name, key in [
                ("API ID", "telethon_api_id"),
                ("API Hash", "telethon_api_hash"),
                ("Номер телефона", "telethon_phone"),
                ("Токен бота", "bot_token"),
                ("Каналы", "channels"),
                ("Целевая фраза", "target_phrase"),
            ]
            if not cfg.get(key)
        ]
        if missing:
            return False, f"Не заполнено: {', '.join(missing)}"
        return True, ""

    def _parse_channels(self, raw: str) -> list[str]:
        """Normalize usernames and numeric chat IDs once at startup."""
        return [c.lstrip("@").strip() for c in raw.split(",") if c.strip()]

    # ── Bot handlers (aiogram 2.x) ─────────────────────────────────────────

    async def _cmd_start(self, message: types.Message) -> None:
        self.notify_chat_id = message.from_user.id
        cfg = self._config()
        cfg["notify_chat_id"] = self.notify_chat_id
        app_config.save_config(cfg)
        username = f"@{message.from_user.username}" if message.from_user.username else "unknown"
        self.log(f"✅ Бот активирован для {username}")

    async def _cmd_help(self, message: types.Message) -> None:
        await message.answer(
            "Доступные команды:\n"
            "/start — активировать уведомления\n"
            "/help — показать справку\n"
            "/status — статус мониторинга"
        )

    async def _cmd_status(self, message: types.Message) -> None:
        state = "🟢 Работает" if self.is_running else "🔴 Остановлен"
        await message.answer(f"Мониторинг: {state}")

    # ── Channel handler ────────────────────────────────────────────────────

    async def _on_channel_message(self, event) -> None:
        text = event.message.message
        if not text:
            return

        cfg = self._config()
        target = cfg.get("target_phrase", "").strip().lower()

        if target and target not in text.lower():
            return

        # Build link
        if event.chat.username:
            link = f"https://t.me/{event.chat.username}/{event.message.id}"
        else:
            link = "Ссылка недоступна (канал частный)"

        alert = (
            f"🚨 <b>Найдено совпадение!</b>\n\n"
            f"📢 <b>Канал:</b> {escape(event.chat.title or 'Без названия')}\n"
            f"📝 <b>Текст:</b> {escape(_truncate(text))}\n"
            f"🔗 <b>Ссылка:</b> {escape(link)}"
        )

        if self.notify_chat_id and self.bot:
            try:
                await self.bot.send_message(
                    chat_id=self.notify_chat_id, text=alert, parse_mode="HTML"
                )
                self.log(f"📨 Уведомление из '{event.chat.title}'")
            except Exception as exc:
                self.log(f"❌ Ошибка отправки: {exc}")
        else:
            self.log("⚠️ Chat ID не установлен. Отправь /start боту")

    # ── Telethon client ────────────────────────────────────────────────────

    async def _run_telethon(self, cfg: dict) -> None:
        self.log("📡 Подключение к Telegram (MTProto)…")

        api_id = int(cfg["telethon_api_id"])
        session_path = app_config.DATA_DIR / cfg.get("session_name", "monitor_session")

        self.telethon_client = TelegramClient(
            session_path, api_id, cfg["telethon_api_hash"]
        )

        self.set_status("Авторизация…", False)
        self.log("🔐 Авторизация…")

        # Prepare start kwargs
        start_kwargs = {"phone": cfg["telethon_phone"]}
        if cfg.get("telethon_password"):
            start_kwargs["password"] = cfg["telethon_password"]

        try:
            await self.telethon_client.start(**start_kwargs)
        except (PhoneCodeInvalidError, PhoneCodeExpiredError, PhoneCodeEmptyError, EOFError):
            self.log("📱 Запрос кода подтверждения…")
            self._verification_event = asyncio.Event()

            # Try to show code input screen
            if _code_input_screen:
                _code_input_screen.set_service(self)
                from kivy.clock import Clock
                def switch_to_code(_):
                    _code_input_screen.manager.current = "code_input"
                Clock.schedule_once(switch_to_code, 0.5)

            # Wait for user to enter code
            await self._verification_event.wait()

            if self._verification_code:
                self.log("🔑 Код получен, повторная попытка…")
                try:
                    await self.telethon_client.sign_in(
                        phone=cfg["telethon_phone"],
                        code=self._verification_code,
                        password=cfg.get("telethon_password") or None,
                    )
                except Exception as exc2:
                    self.log(f"❌ Ошибка с кодом: {exc2}")
                    raise
            else:
                self.log("❌ Код не введён")
                raise RuntimeError("Код подтверждения не введён")
        except SessionPasswordNeededError as exc:
            raise RuntimeError("Требуется пароль 2FA Telegram") from exc
        except Exception:
            raise

        self.log("✅ Авторизация успешна!")

        channels = self._parse_channels(cfg["channels"])
        self.log(f"👀 Мониторинг: {', '.join(channels)}")
        self.log(f"🔍 Фраза: '{cfg['target_phrase']}'")

        # Register handler without decorator to avoid catcher error
        async def handler(event):
            # Filter by monitored channels
            if event.chat:
                chat_username = event.chat.username
                chat_title = event.chat.title
                normalized = {c.lower().lstrip("@") for c in channels}
                if chat_username and chat_username.lower() in normalized:
                    await self._on_channel_message(event)
                elif chat_title and chat_title.lower() in normalized:
                    await self._on_channel_message(event)
                elif event.chat_id is not None and str(event.chat_id) in normalized:
                    await self._on_channel_message(event)

        self.telethon_client.add_event_handler(handler, events.NewMessage())

        self._telethon_ready = True
        self._check_ready()
        self.log("🚀 Telethon запущен!")

        await self.telethon_client.run_until_disconnected()

    # ── Aiogram bot ────────────────────────────────────────────────────────

    async def _run_bot(self, cfg: dict) -> None:
        self.log("🤖 Запуск бота уведомлений…")

        self.bot = Bot(token=cfg["bot_token"])
        # aiogram 2.x requires the Bot instance in Dispatcher constructor.
        self.dp = Dispatcher(self.bot)

        self.dp.register_message_handler(self._cmd_start, commands=['start'])
        self.dp.register_message_handler(self._cmd_help, commands=['help'])
        self.dp.register_message_handler(self._cmd_status, commands=['status'])

        while not self._stopping:
            try:
                await self.bot.get_me()
                self._bot_ready = True
                self._check_ready()
                self.log("🤖 Бот запущен!")
                await self.dp.start_polling(self.bot, polling_timeout=10)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._bot_ready = False
                self.set_status("Ожидание сети бота…", False)
                self.log(f"⚠️ Бот недоступен: {exc}. Повтор через 15 секунд")
                await asyncio.sleep(15)

    # ── Coordination ───────────────────────────────────────────────────────

    def _check_ready(self) -> None:
        if self._telethon_ready and self._bot_ready:
            self.set_status("Мониторинг активен", True)
            self.log("🚀 Мониторинг запущен!")

    async def start_monitoring(self) -> None:
        """Entry point — runs both clients until one stops."""
        ok, msg = self.validate()
        if not ok:
            self.set_status(msg, False)
            self.log(f"❌ Ошибка конфигурации: {msg}")
            return

        cfg = self._config()
        self.set_status("Подключение…", False)
        self._stopping = False
        self._telethon_ready = False
        self._bot_ready = False
        self._event_loop = asyncio.get_running_loop()

        try:
            self._tasks = {
                asyncio.create_task(self._run_telethon(cfg)),
                asyncio.create_task(self._run_bot(cfg)),
            }
            done, pending = await asyncio.wait(
                self._tasks, return_when=asyncio.FIRST_COMPLETED
            )

            for task in done:
                exc = task.exception()
                if exc:
                    raise exc

            if pending and not self._stopping:
                raise RuntimeError("Один из клиентов неожиданно остановлен")

        except Exception as exc:
            self.log(f"❌ Ошибка: {exc}")
            self.set_status(f"Ошибка: {exc}", False)
        finally:
            await self._cleanup()

    async def stop_monitoring(self) -> None:
        self.log("🛑 Остановка мониторинга…")
        self._stopping = True

        if self.dp:
            try:
                await self.dp.stop_polling()
            except RuntimeError:
                pass

        if self.telethon_client and self.telethon_client.is_connected():
            await self.telethon_client.disconnect()

        await self._cleanup()
        self.set_status("Остановлен", False)
        self.log("🛑 Остановлено")

    async def _cleanup(self) -> None:
        for task in self._tasks:
            if not task.done():
                task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        if self.telethon_client:
            try:
                await self.telethon_client.disconnect()
            except Exception:
                pass
            self.telethon_client = None
        if self.bot and self.bot.session:
            try:
                await self.bot.session.close()
            except Exception:
                pass
            self.bot = None
        self.dp = None
        self._event_loop = None

        self.is_running = False
        if not self._stopping:
            self.set_status("Неожиданная остановка", False)

    # ── UI helpers ──────────────────────────────────────────────────────────

    def get_log(self) -> List[str]:
        return list(self.log_messages)

    def clear_log(self) -> None:
        self.log_messages.clear()
        try:
            app_config.LOG_FILE.unlink(missing_ok=True)
        except OSError:
            pass

    # ── Verification code ──────────────────────────────────────────────────

    def submit_verification_code(self, code: str) -> None:
        """Called when user submits verification code from UI."""
        self._verification_code = code
        if self._verification_event and self._event_loop:
            self._event_loop.call_soon_threadsafe(self._verification_event.set)
        self.log("✅ Код подтверждения отправлен")

    def cancel_verification(self) -> None:
        """Called when user cancels code input."""
        self._verification_code = None
        if self._verification_event and self._event_loop:
            self._event_loop.call_soon_threadsafe(self._verification_event.set)
        self.log("❌ Ввод кода отменён")
