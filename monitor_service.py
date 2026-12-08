"""
Telegram Channel Monitor — Service layer.

Monitors Telegram channels via MTProto and reports matches in the in-app log.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Callable, List, Optional

from telethon import TelegramClient, events
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    SessionPasswordNeededError,
    SessionRevivedError,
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
    """Monitors Telegram channels and logs matching messages."""

    def __init__(self) -> None:
        self.telethon_client: Optional[TelegramClient] = None
        self.is_running = False

        # Callbacks set by the UI layer
        self._on_log: Optional[Callable[[str], None]] = None
        self._on_status: Optional[Callable[[str, bool], None]] = None

        # Internal state
        self.log_messages: List[str] = []
        self._tasks: set[asyncio.Task] = set()
        self._stopping = False
        self._telethon_ready = False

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
            "🚨 Найдено совпадение!\n"
            f"📢 Канал: {event.chat.title or 'Без названия'}\n"
            f"📝 Текст: {_truncate(text)}\n"
            f"🔗 Ссылка: {link}"
        )
        self.log(alert)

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

        await self.telethon_client.connect()
        if await self.telethon_client.is_user_authorized():
            self.log("✅ Существующая сессия Telegram восстановлена")
        else:
            self.log("📱 Отправляем код подтверждения…")
            await self.telethon_client.send_code_request(cfg["telethon_phone"])
            self._verification_code = None
            self._verification_event = asyncio.Event()
            if _code_input_screen:
                _code_input_screen.set_service(self)
                from kivy.clock import Clock
                Clock.schedule_once(lambda _: _code_input_screen.open(), 0.2)
            await self._verification_event.wait()
            if not self._verification_code:
                raise RuntimeError("Код подтверждения не введён")
            try:
                await self.telethon_client.sign_in(
                    phone=cfg["telethon_phone"], code=self._verification_code
                )
            except PhoneCodeInvalidError:
                raise RuntimeError("Неверный код подтверждения. Попробуйте ещё раз.")
            except PhoneCodeExpiredError:
                raise RuntimeError("Код подтверждения истёк. Запросите новый.")
            except SessionPasswordNeededError:
                password = cfg.get("telethon_password")
                if not password:
                    raise RuntimeError("Требуется пароль 2FA Telegram")
                try:
                    await self.telethon_client.sign_in(password=password)
                except PasswordHashInvalidError:
                    raise RuntimeError("Неверный пароль 2FA")
            except SessionRevivedError:
                self.log("🔄 Сессия обновлена, переподключение…")
                await self.telethon_client.connect()
            except Exception as exc:
                raise RuntimeError(f"Ошибка авторизации: {exc}")

        self.log("✅ Авторизация успешна!")

        # Dismiss the code dialog after successful auth
        if _code_input_screen:
            from kivy.clock import Clock
            Clock.schedule_once(lambda _: _code_input_screen.dismiss(), 0.5)

        channels = self._parse_channels(cfg["channels"])
        self.log(f"👀 Мониторинг: {', '.join(channels)}")
        self.log(f"🔍 Фраза: '{cfg['target_phrase']}'")

        # Register handler — filter by monitored channels
        async def handler(event):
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

    # ── Coordination ───────────────────────────────────────────────────────

    def _check_ready(self) -> None:
        if self._telethon_ready:
            self.set_status("Мониторинг активен", True)
            self.log("🚀 Мониторинг запущен!")

    async def start_monitoring(self) -> None:
        """Start MTProto monitoring."""
        ok, msg = self.validate()
        if not ok:
            self.set_status(msg, False)
            self.log(f"❌ Ошибка конфигурации: {msg}")
            return

        cfg = self._config()
        self.set_status("Подключение…", False)
        self._stopping = False
        self._telethon_ready = False
        self._event_loop = asyncio.get_running_loop()

        try:
            self._tasks = {asyncio.create_task(self._run_telethon(cfg))}
            done, pending = await asyncio.wait(
                self._tasks, return_when=asyncio.FIRST_COMPLETED
            )

            for task in done:
                exc = task.exception()
                if exc:
                    raise exc

            if pending and not self._stopping:
                raise RuntimeError("Клиент неожиданно остановлен")

        except Exception as exc:
            self.log(f"❌ Ошибка: {exc}")
            self.set_status(f"Ошибка: {exc}", False)
        finally:
            await self._cleanup()

    async def stop_monitoring(self) -> None:
        self.log("🛑 Остановка мониторинга…")
        self._stopping = True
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
        else:
            self.log("❌ Ошибка: нет активного event loop для приёма кода")

    def cancel_verification(self) -> None:
        """Called when user cancels code input."""
        self._verification_code = None
        if self._verification_event and self._event_loop:
            self._event_loop.call_soon_threadsafe(self._verification_event.set)
            self.log("❌ Ввод кода отменён")
        else:
            self.log("❌ Ошибка: нет активного event loop для отмены кода")
