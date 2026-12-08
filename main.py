"""
Telegram Channel Monitor — Android App (Kivy UI).
Two screens: Settings and Monitoring dashboard.
"""

from __future__ import annotations

import threading
import json
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import Screen, ScreenManager, FadeTransition
from kivy.uix.textinput import TextInput

import config as cfg
from monitor_service import MonitorService, set_code_input_screen

# ── Colours ──────────────────────────────────────────────────────────────────

PRIMARY = (0.1, 0.4, 0.8)
DARK_BG = (0.08, 0.08, 0.12)
CARD_BG = (0.14, 0.14, 0.20)
SUCCESS = (0.2, 0.7, 0.3)
DANGER = (0.8, 0.2, 0.2)
TEXT = (0.95, 0.95, 0.95)
TEXT_DIM = (0.6, 0.6, 0.65)


# ── Screens ──────────────────────────────────────────────────────────────────

class SettingsScreen(Screen):
    """API credentials and channel configuration."""

    def __init__(self, service: MonitorService, **kwargs):
        super().__init__(**kwargs)
        self._service = service
        self._inputs: dict[str, TextInput] = {}
        self._build_ui()
        self._load_config()
        self._picker_request_code = 4817
        self._export_request_code = 4818
        self._bind_android_picker()

    def _bind_android_picker(self) -> None:
        """Listen for the result of Android's document picker when available."""
        try:
            from android import activity
            activity.bind(on_activity_result=self._on_android_activity_result)
            self._android_activity = activity
        except ImportError:
            self._android_activity = None

    # ── UI ───────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = BoxLayout(orientation="vertical", padding=15, spacing=10)

        title = Label(
            text="⚙️ Настройки", font_size="20sp", color=TEXT,
            size_hint_y=None, height=50,
        )
        layout.add_widget(title)

        # ── Поля в прокручиваемой области (занимает всё свободное место) ──
        scroll = ScrollView(size_hint_y=1)
        scroll_content = BoxLayout(
            orientation="vertical", size_hint_y=None, spacing=10,
            padding=(0, 10),
        )
        scroll_content.bind(
            minimum_height=scroll_content.setter("height"),
        )

        fields = [
            (
                "API ID", "telethon_api_id",
                "my.telegram.org → Apps → Create app →\nВзять цифру (напр. 21054837)",
            ),
            (
                "API Hash", "telethon_api_hash",
                "my.telegram.org → Apps → Create app →\nВзять строку (напр. a1b2c3d4e5f6)",
            ),
            (
                "Номер телефона", "telethon_phone",
                "Ваш номер для входа в Telegram\n(напр. +79991234567)",
            ),
            (
                "Пароль (2FA)", "telethon_password",
                "Двухфакторный пароль Telegram\n(если установлен, иначе оставить пустым)",
            ),
            (
                "Каналы", "channels",
                "Имена каналов через запятую\n(напр. @durov,@paveldurov)",
            ),
            (
                "Целевая фраза", "target_phrase",
                "Текст для поиска в постах\n(напр. скидка,акция,бесплатно)",
            ),
        ]

        for label_text, key, hint in fields:
            row = BoxLayout(size_hint_y=None, height=50, spacing=10)
            lbl = Label(
                text=label_text, color=TEXT_DIM, size_hint_x=0.35, halign="right",
            )
            txt = TextInput(
                hint_text=hint, multiline=False, size_hint_x=0.65,
                font_size="14sp", background_color=CARD_BG, foreground_color=TEXT,
            )
            row.add_widget(lbl)
            row.add_widget(txt)
            self._inputs[key] = txt
            scroll_content.add_widget(row)

        scroll.add_widget(scroll_content)
        layout.add_widget(scroll)

        # ── Кнопки фиксированные внизу ──
        save_btn = Button(
            text="💾 Сохранить", size_hint_y=None, height=50,
            background_color=PRIMARY, color=TEXT, font_size="16sp",
        )
        save_btn.bind(on_press=lambda *_: self._save_config())
        layout.add_widget(save_btn)

        # Config management buttons
        config_btns = BoxLayout(size_hint_y=None, height=140, spacing=10)

        export_btn = Button(
            text="📤 Экспорт", size_hint_x=0.5,
            background_color=(0.2, 0.5, 0.2), color=TEXT, font_size="14sp",
        )
        export_btn.bind(on_press=lambda *_: self._export_config())
        config_btns.add_widget(export_btn)

        import_btn = Button(
            text="📥 Импорт", size_hint_x=0.5,
            background_color=(0.5, 0.2, 0.5), color=TEXT, font_size="14sp",
        )
        import_btn.bind(on_press=lambda *_: self._import_config())
        config_btns.add_widget(import_btn)

        layout.add_widget(config_btns)

        reset_btn = Button(
            text="🗑 Сбросить конфиг", size_hint_y=None, height=45,
            background_color=DANGER, color=TEXT, font_size="14sp",
        )
        reset_btn.bind(on_press=lambda *_: self._reset_config())
        layout.add_widget(reset_btn)

        monitor_btn = Button(
            text="📡 К мониторингу →", size_hint_y=None, height=55,
            background_color=SUCCESS, color=(1, 1, 1), font_size="18sp", bold=True,
        )
        monitor_btn.bind(on_press=lambda *_: self._go_to_monitor())
        layout.add_widget(monitor_btn)

        self.add_widget(layout)

    # ── Actions ────────────────────────────────────────────────────────────

    def _load_config(self) -> None:
        """Load saved config and populate fields."""
        data = cfg.load_config()
        for key, txt in self._inputs.items():
            txt.text = data.get(key, "")

    def _save_config(self) -> None:
        """Save all fields to config file."""
        data = {k: t.text for k, t in self._inputs.items()}
        cfg.save_config(data)

    def _export_config(self) -> None:
        """Export config to a JSON file."""
        if self._android_activity:
            self._open_android_export_picker()
            return
        try:
            import datetime
            # Use app's internal directory
            export_dir = cfg.DATA_DIR
            export_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = str(export_dir / f"tgmonitor_config_{timestamp}.json")
            
            success, message = cfg.export_config(filepath)
            self._show_message(message, success)
        except Exception as e:
            self._show_message(f"❌ Ошибка экспорта: {e}", False)

    def _open_android_export_picker(self) -> None:
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
        intent.setType("application/json")
        intent.putExtra(Intent.EXTRA_TITLE, "tgmonitor_config.json")
        PythonActivity.mActivity.startActivityForResult(intent, self._export_request_code)

    def _import_config(self) -> None:
        """Import config from a JSON file."""
        if self._android_activity:
            self._open_android_picker()
            return
        self._import_latest_internal_config()

    def _open_android_picker(self) -> None:
        """Open Android's system picker and request a readable JSON document."""
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        Intent = autoclass("android.content.Intent")
        intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
        # Android providers often report downloaded JSON as text/plain or
        # application/octet-stream, so MIME filtering must stay broad.
        intent.setType("*/*")
        PythonActivity.mActivity.startActivityForResult(intent, self._picker_request_code)

    def _on_android_activity_result(self, request_code, result_code, intent) -> None:
        if request_code == self._export_request_code:
            self._save_android_export(result_code, intent)
            return
        if request_code != self._picker_request_code or not intent:
            return
        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")
            if result_code != Activity.RESULT_OK:
                return
            uri = intent.getData()
            if not uri:
                self._show_message("❌ Файл не выбран", False)
                return
            imported = self._copy_android_uri(uri)
            self._on_config_file_selected(str(imported))
        except Exception as exc:
            self._show_message(f"❌ Ошибка выбора файла: {exc}", False)

    def _save_android_export(self, result_code, intent) -> None:
        if not intent:
            return
        try:
            from jnius import autoclass

            Activity = autoclass("android.app.Activity")
            if result_code != Activity.RESULT_OK or not intent.getData():
                return
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            resolver = PythonActivity.mActivity.getContentResolver()
            stream = resolver.openOutputStream(intent.getData())
            if stream is None:
                raise OSError("Android не открыл файл для записи")
            try:
                payload = json.dumps(
                    cfg.load_config(), ensure_ascii=False, indent=2
                ).encode("utf-8")
                stream.write(payload)
            finally:
                stream.close()
            self._show_message("✅ Конфиг экспортирован", True)
        except Exception as exc:
            self._show_message(f"❌ Ошибка экспорта: {exc}", False)

    def _copy_android_uri(self, uri) -> Path:
        """Copy a content:// URI into private storage before parsing it."""
        from jnius import autoclass

        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        resolver = PythonActivity.mActivity.getContentResolver()
        stream = resolver.openInputStream(uri)
        if stream is None:
            raise OSError("Android не открыл выбранный файл")
        destination = cfg.DATA_DIR / "imported_config.json"
        try:
            # java.io.InputStream.read(bytearray) is not consistently bridged
            # by pyjnius on Android releases. Config files are small, so use
            # the portable one-byte read API instead.
            content = bytearray()
            while True:
                value = stream.read()
                if value < 0:
                    break
                content.append(value)
            destination.write_bytes(content)
        finally:
            stream.close()
        return destination

    def _on_config_file_selected(self, selection) -> None:
        """Import the file returned by Android's system picker."""
        if not selection:
            return
        filepath = selection[0] if isinstance(selection, (list, tuple)) else selection
        try:
            success, message = cfg.import_config(str(filepath))
            if success:
                self._load_config()
            self._show_message(message, success)
        except Exception as e:
            self._show_message(f"❌ Ошибка импорта: {e}", False)

    def _import_latest_internal_config(self) -> None:
        """Desktop fallback for importing a JSON already in app storage."""
        config_files = list(cfg.DATA_DIR.glob("*.json"))
        if not config_files:
            self._show_message("❌ Выберите JSON-файл через системный диалог", False)
            return
        latest = max(config_files, key=lambda p: p.stat().st_mtime)
        self._on_config_file_selected(str(latest))

    def _reset_config(self) -> None:
        """Reset config to defaults."""
        if cfg.reset_config():
            self._load_config()
            self._show_message("✅ Конфиг сброшен", True)
        else:
            self._show_message("❌ Ошибка сброса конфига", False)

    def _show_message(self, message: str, success: bool) -> None:
        """Show a temporary message to the user."""
        try:
            msg_label = Label(
                text=message,
                color=SUCCESS if success else DANGER,
                font_size="12sp",
                size_hint_y=None,
                height=25,
            )
            # Add to the screen directly (self IS the content)
            self.add_widget(msg_label)
            Clock.schedule_once(
                lambda _: self.remove_widget(msg_label) if msg_label in self.children else None,
                3
            )
        except Exception:
            pass  # Silently fail - don't crash the app

    def _go_to_monitor(self) -> None:
        self._save_config()
        self.manager.current = "monitor"
        monitor_screen = self.manager.get_screen("monitor")
        monitor_screen.set_service(self._service)


class CodeInputDialog(Popup):
    """Popup dialog for entering SMS verification code."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._service: MonitorService | None = None
        self._auto_dismiss = False
        self._build_ui()

    def _build_ui(self) -> None:
        layout = BoxLayout(orientation="vertical", padding=20, spacing=15)
        layout.size_hint = (0.9, None)
        layout.height = 300

        title = Label(
            text="🔐 Введите код подтверждения",
            font_size="18sp", color=TEXT, size_hint_y=None, height=45,
        )
        layout.add_widget(title)

        hint = Label(
            text="Telegram отправил код на ваш номер.\nВведите его здесь:",
            font_size="13sp", color=TEXT_DIM, size_hint_y=None, height=50,
        )
        layout.add_widget(hint)

        self._code_input = TextInput(
            hint_text="Код из SMS", multiline=False,
            size_hint=(1, 0.25), font_size="20sp",
            background_color=CARD_BG, foreground_color=TEXT,
            input_filter="digits",
        )
        layout.add_widget(self._code_input)

        submit_btn = Button(
            text="✅ Подтвердить", size_hint_y=None, height=50,
            background_color=SUCCESS, color=(1, 1, 1), font_size="16sp",
        )
        submit_btn.bind(on_press=lambda *_: self._submit_code())
        layout.add_widget(submit_btn)

        cancel_btn = Button(
            text="❌ Отмена", size_hint_y=None, height=45,
            background_color=CARD_BG, color=TEXT_DIM, font_size="14sp",
        )
        cancel_btn.bind(on_press=lambda *_: self._cancel())
        layout.add_widget(cancel_btn)

        self.content = layout

    def set_service(self, service: MonitorService) -> None:
        self._service = service

    def _submit_code(self) -> None:
        code = self._code_input.text.strip()
        if not code:
            return
        if not self._service:
            self._show_error("❌ Сервис не инициализирован")
            return
        try:
            self._service.submit_verification_code(code)
            self._code_input.text = ""
            self._code_input.hint_text = "⏳ Проверка кода…"
            self._code_input.disabled = True
            self._auto_dismiss = True
        except Exception as exc:
            self._show_error(f"❌ Ошибка отправки кода: {exc}")

    def _cancel(self) -> None:
        if self._service:
            self._service.cancel_verification()
        self._code_input.disabled = False
        self._code_input.hint_text = "Код из SMS"
        self.dismiss()

    def _show_error(self, message: str) -> None:
        error_label = Label(
            text=message, color=(0.8, 0.2, 0.2), font_size="12sp",
            size_hint_y=None, height=25,
        )
        self.content.add_widget(error_label)
        Clock.schedule_once(
            lambda _: self.content.remove_widget(error_label)
            if error_label in self.content.children else None,
            3,
        )

    def on_dismiss(self) -> None:
        """Cancel verification when dialog is dismissed."""
        if self._service and not self._auto_dismiss:
            self._service.cancel_verification()


class MonitorScreen(Screen):
    """Live monitoring dashboard with log."""

    def __init__(self, code_dialog: CodeInputDialog, **kwargs):
        super().__init__(**kwargs)
        self._service: MonitorService | None = None
        self._loop = None
        self._busy = False
        self._log_labels: list[Label] = []
        self._code_dialog = code_dialog

    # ── Service wiring ───────────────────────────────────────────────────

    def set_service(self, service: MonitorService) -> None:
        self._service = service
        service.set_callbacks(
            on_log=self._queue_log,
            on_status=self._queue_status,
        )

    def _queue_log(self, message: str) -> None:
        Clock.schedule_once(lambda _: self._add_log(message), 0)

    def _queue_status(self, status: str, running: bool) -> None:
        Clock.schedule_once(lambda _: self._update_status(status, running), 0)

    # ── UI ───────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        layout = BoxLayout(orientation="vertical", padding=15, spacing=10)

        # Status bar
        top = BoxLayout(size_hint_y=None, height=60, spacing=10)
        self._status_label = Label(
            text="⏸ Не запущен", color=TEXT_DIM, font_size="14sp",
        )
        top.add_widget(self._status_label)

        self._start_btn = Button(
            text="▶ Старт", size_hint_x=None, width=100,
            background_color=SUCCESS, color=(1, 1, 1), font_size="14sp",
        )
        self._start_btn.bind(on_press=lambda *_: self._start_monitoring())
        top.add_widget(self._start_btn)

        self._stop_btn = Button(
            text="⏹ Стоп", size_hint_x=None, width=100,
            background_color=DANGER, color=TEXT, font_size="14sp", disabled=True,
        )
        self._stop_btn.bind(on_press=lambda *_: self._stop_monitoring())
        top.add_widget(self._stop_btn)

        layout.add_widget(top)

        # Separator
        layout.add_widget(Label(text="", size_hint_y=None, height=5))

        # Log header
        log_header = Label(
            text="📋 Лог событий", color=TEXT_DIM,
            size_hint_y=None, height=35, font_size="13sp",
        )
        layout.add_widget(log_header)

        # Clear button
        clear_btn = Button(
            text="🗑 Очистить", size_hint_y=None, height=35,
            background_color=CARD_BG, color=TEXT_DIM, font_size="12sp",
        )
        clear_btn.bind(on_press=lambda *_: self._clear_log())
        layout.add_widget(clear_btn)

        layout.add_widget(Label(
            text=f"Лог сохраняется: {cfg.LOG_FILE.name}",
            color=TEXT_DIM, size_hint_y=None, height=25, font_size="11sp",
        ))

        # Log scroll view
        scroll = ScrollView(size_hint=(1, 0.85))
        self._log_layout = BoxLayout(
            orientation="vertical", size_hint_y=None,
        )
        self._log_layout.bind(minimum_height=self._log_layout.setter("height"))
        scroll.add_widget(self._log_layout)
        layout.add_widget(scroll)

        # Back button
        back_btn = Button(
            text="← Назад к настройкам", size_hint_y=None, height=45,
            background_color=CARD_BG, color=TEXT_DIM, font_size="14sp",
        )
        back_btn.bind(on_press=lambda *_: self._go_back())
        layout.add_widget(back_btn)

        self.add_widget(layout)

    # ── Log ────────────────────────────────────────────────────────────────

    def _add_log(self, message: str) -> None:
        lbl = Label(
            text=message, color=TEXT, font_size="11sp",
            size_hint_y=None,
            text_size=(self._log_layout.width - 20, None),
            halign="left", valign="top", markup=True,
        )
        lbl.bind(
            texture_size=lambda instance, size: setattr(instance, "height", size[1] + 8)
        )
        self._log_layout.add_widget(lbl)
        self._log_labels.append(lbl)

        # Prune old entries
        while len(self._log_labels) > 200:
            old = self._log_labels.pop(0)
            self._log_layout.remove_widget(old)

    def _clear_log(self) -> None:
        for lbl in self._log_labels:
            self._log_layout.remove_widget(lbl)
        self._log_labels.clear()
        if self._service:
            self._service.clear_log()

    # ── Status ─────────────────────────────────────────────────────────────

    def _update_status(self, status: str, running: bool) -> None:
        prefix = "🟢" if running else "⏸"
        self._status_label.text = f"{prefix} {status}"
        self._status_label.color = SUCCESS if running else TEXT_DIM
        self._start_btn.disabled = running
        if self._busy:
            self._start_btn.disabled = True
        self._stop_btn.disabled = not running

    # ── Monitoring lifecycle ───────────────────────────────────────────────

    def _start_monitoring(self) -> None:
        if self._busy:
            return
        self._busy = True
        self._start_btn.text = "⏳ Запуск…"
        self._start_btn.disabled = True
        self._stop_btn.disabled = False

        thread = threading.Thread(target=self._run_async, daemon=True)
        thread.start()

    def _run_async(self) -> None:
        import asyncio
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)

        try:
            loop.run_until_complete(self._service.start_monitoring())
        except Exception as exc:
            if self._service:
                self._service.log(f"Критическая ошибка: {exc}")
        finally:
            loop.close()
            self._loop = None
            self._busy = False
            Clock.schedule_once(
                lambda _: (
                    setattr(self._start_btn, "text", "▶ Старт"),
                    setattr(self._start_btn, "disabled", False),
                    setattr(self._stop_btn, "disabled", True),
                ), 0,
            )

    def _stop_monitoring(self) -> None:
        import asyncio
        if self._service and self._loop and self._loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self._service.stop_monitoring(), self._loop,
            )

    def _go_back(self) -> None:
        self.manager.current = "settings"


# ── App ──────────────────────────────────────────────────────────────────────

class MonitorApp(App):
    def build(self) -> ScreenManager:
        sm = ScreenManager(transition=FadeTransition(duration=0.2))
        service = MonitorService()

        # Create code dialog (popup, not a separate screen)
        code_dialog = CodeInputDialog()
        set_code_input_screen(code_dialog)

        sm.add_widget(SettingsScreen(service, name="settings"))
        sm.add_widget(MonitorScreen(code_dialog, name="monitor"))

        return sm


if __name__ == "__main__":
    print("=== Telegram Monitor starting ===")
    try:
        MonitorApp().run()
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print(f"=== FATAL: {exc} ===")
