# Telegram Monitor — Android App

Android-приложение для мониторинга Telegram-каналов на наличие определённой фразы.

## Что умеет

- ⚙️ Настройки прямо в приложении (API ID, Hash, токен бота, каналы, фраза)
- 📡 Фоновый мониторинг 3 каналов
- 🔔 Push-уведомления через бота при нахождении фразы
- 📋 Лог событий в реальном времени
- 🌙 Тёмная тема

## Установка

### Способ 1: GitHub Actions (любая ОС — рекомендуется)

1. Запушь проект на GitHub
2. Перейди в **Actions** → **Build Android**
3. Нажми **Run workflow** или подожди автозапуска при push
4. Скачай APK из артефактов

### Способ 2: Buildozer (Linux — для разработки)

Buildozer работает только на **Linux** (Ubuntu/Debian).

```bash
# 1. Установи зависимости
sudo apt update
sudo apt install -y python3-pip build-essential git \
    python3-dev ffmpeg libsdl2-dev libsdl2-image2.0-dev \
    libsdl2-mixer2.0-dev libsdl2-ttf2.0-dev libportmidi-dev \
    libswscale-dev libavformat-dev libavcodec-dev \
    zlib1g-dev libgstreamer1.0 gstreamer1.0-plugins-base \
    gstreamer1.0-plugins-good openjdk-17-jdk wget

# 2. Установи buildozer
pip install buildozer cython

# 3. Установи Android SDK/NDK (первый раз — долго)
buildozer android sdk

# 4. Собери APK
buildozer android debug

# APK будет в каталоге `bin/`.
```

### Способ 3: Termux (на самом Android)

Если не хочешь собирать APK, запусти прямо на телефоне:

```bash
# Установи Termux из F-Droid (не Play Market!)
pkg update
pkg upgrade
pkg install python git ffmpeg

# Установи зависимости
pip install telethon aiogram kivy

# Скопируй файлы проекта в Termux
# Запусти: python main.py
```

## Структура проекта

```
./
├── main.py              # Kivy-приложение (UI)
├── config.py            # Сохранение настроек (JSON)
├── monitor_service.py   # Логика мониторинга (Telethon + aiogram)
├── buildozer.spec       # Конфигурация сборки APK
├── .github/workflows/   # GitHub Actions
└── README.md            # Этот файл
```

## Как работает

```
┌──────────────────────────────────────┐
│         Android App (Kivy)           │
│  ┌────────────┐   ┌───────────────┐  │
│  │  Настройки │──▶│  Monitor      │  │
│  │  (JSON)    │   │  Service      │  │
│  └────────────┘   └───────┬───────┘  │
│                           │           │
│                    ┌──────▼───────┐   │
│                    │ Telethon     │   │
│                    │ (чтение     │   │
│                    │  каналов)    │   │
│                    └──────┬───────┘   │
│                           │           │
│                    ┌──────▼───────┐   │
│                    │ aiogram      │   │
│                    │ (уведомления)│   │
│                    └──────────────┘   │
└──────────────────────────────────────┘
```

## Настройка

1. Запусти приложение
2. Перейди в **Настройки**
3. Заполни поля:
   - **API ID** и **API Hash** → [my.telegram.org](https://my.telegram.org)
   - **Номер телефона** → твой номер для авторизации
   - **Токен бота** → от @BotFather
   - **Каналы** → через запятую, без @ (например: `chan1,chan2,chan3`)
   - **Целевая фраза** → что искать
4. Нажми **💾 Сохранить**
5. Перейди в **Мониторинг** → **▶ Старт**
6. При первом запуске введи код из Telegram
7. Напиши своему боту `/start` для активации уведомлений

## Возможные проблемы

| Проблема | Решение |
|----------|---------|
| Сборка падает с ошибкой NDK | Попробуй `android.ndk = 23b` |
| Приложение крашится при старте | Проверь лог: `adb logcat | grep python` |
| Не подключается к Telegram | Проверь API ID/Hash и номер телефона |
| Нет звука уведомлений | Разреши уведомления в настройках Android |
| Большой размер APK (~50-80MB) | Это нормально — включает Python-интерпретатор |

## Размер APK

Ожидаемый размер: **50-80 MB** (включает Python, все библиотеки и Kivy).

## Обновление

Чтобы обновить приложение:
1. Измени код
2. Запусти `buildozer android debug` снова
3. Установи новый APK поверх старого






## Технические заметки

Проект собирается из корня репозитория. Настройки хранятся во внутреннем
каталоге приложения; экспорт может содержать токен бота и пароль 2FA, поэтому
его нельзя передавать третьим лицам.

Импорт использует `plyer.filechooser`, если он доступен в среде. Текущий
Android recipe не включает `plyer`, поэтому полноценный системный file picker
нужно добавить отдельным поддерживаемым recipe перед использованием импорта из
публичной папки Downloads.

## Исторический обзор реализации

### 📁 Структура проекта

```
test_bot/
├── main.py                          # UI: Kivy-приложение (324 строки)
├── monitor_service.py               # Сервис: Telethon + aiogram (295 строк)
├── config.py                        # Конфигурация: JSON-хранилище (47 строк)
├── buildozer.spec                   # Скрипт сборки APK (73 строки)
├── .github/workflows/build-android.yml  # CI/CD: GitHub Actions (81 строка)
├── .gitignore                       # Игнорируемые файлы
└── pythonforandroid/                # Кастомный recipe для Kivy (не используется в финальной сборке)
```

---

### 1. `main.py` — UI-слой (Kivy)

**Это «лицо» приложения.** Kivy — фреймворк для кроссплатформенных GUI на Python. На Android запускается через обёртку `org.kivy.android.PythonActivity`.

#### Блок: Импорты (строки 1-20)
```python
from kivy.app import App              # Главный класс — точка входа Kivy
from kivy.clock import Clock          # Безопасный вызов UI из потоков
from kivy.uix.boxlayout import BoxLayout  # Раскладка виджетов (вертикальная/горизонтальная)
from kivy.uix.button import Button    # Кнопки
from kivy.uix.label import Label      # Текстовые метки
from kivy.uix.scrollview import ScrollView  # Прокручиваемая область
from kivy.uix.screenmanager import Screen, ScreenManager, FadeTransition  # Навигация между экранами
from kivy.uix.textinput import TextInput  # Поля ввода
```

#### Блок: Цвета (строки 24-30)
```python
PRIMARY = (0.1, 0.4, 0.8)    # Синий — кнопка «Сохранить»
DARK_BG = (0.08, 0.08, 0.12) # Тёмный фон
CARD_BG = (0.14, 0.14, 0.20) # Фон полей ввода
SUCCESS = (0.2, 0.7, 0.3)    # Зелёный — кнопка «Старт» / «К мониторингу»
DANGER = (0.8, 0.2, 0.2)     # Красный — кнопка «Стоп»
TEXT = (0.95, 0.95, 0.95)    # Белый текст
TEXT_DIM = (0.6, 0.6, 0.65)  # Серый текст (подписи)
```
RGBA-кортежи, каждый канал 0.0–1.0.

#### Блок: `SettingsScreen` (строки 35-143) — Экран настроек

**`__init__`** (строки 38-43):
- Принимает `MonitorService` — единый сервис для обоих экранов
- `self._inputs` — словарь `{ключ: TextInput}` для доступа к полям
- Вызывает `_build_ui()` (строит интерфейс) и `_load_config()` (загружает сохранённые данные)

**`_build_ui()`** (строки 47-125):
```
┌──────────────────────────┐
│ ⚙️ Настройки             │ ← Title (Label, 50dp)
├──────────────────────────┤
│ ┌──────────────────────┐ │
│ │ API ID               │ │ ← ScrollView (занимает всё свободное место)
│ │ my.telegram.org →    │ │   ┌────────────┬──────────────┐
│ │ Apps → Create app    │ │   │ API ID     │ [поле ввода] │
│ │ Взять цифру          │ │   │ API Hash   │ [поле ввода] │
│ │                      │ │   │ Телефон    │ [поле ввода] │
│ │ API Hash             │ │   │ Токен бота │ [поле ввода] │
│ │ ...                  │ │   │ Каналы     │ [поле ввода] │
│ │ ...                  │ │   │ Фраза      │ [поле ввода] │
│ └──────────────────────┘ │
├──────────────────────────┤
│ 💾 Сохранить             │ ← Кнопка (фиксированная, 50dp)
│ 📡 К мониторингу →       │ ← Кнопка (фиксированная, 55dp)
└──────────────────────────┘
```

Каждая строка — `BoxLayout` горизонтальный:
- `Label` (label) — `size_hint_x=0.35` (35% ширины), выровнен по правому краю
- `TextInput` (input) — `size_hint_x=0.65` (65% ширины), `multiline=False`, `font_size=14sp`
- `background_color=CARD_BG` — тёмный фон поля
- `foreground_color=TEXT` — белый текст

**`_load_config()`** (строки 129-132):
- Загружает JSON из `config.py`
- Заполняет все поля ввода сохранёнными значениями

**`_save_config()`** (строки 134-136):
- Считывает `text` из каждого `TextInput`
- Сохраняет в JSON через `cfg.save_config()`

**`_go_to_monitor()`** (строки 138-142):
- Сначала сохраняет конфиг
- Переключает экран: `self.manager.current = "monitor"`
- Получает экран мониторинга и передаёт ему `MonitorService`

#### Блок: `MonitorScreen` (строки 145-308) — Экран мониторинга

**`set_service()`** (строки 157-162):
- Получает `MonitorService` от SettingsScreen
- Регистрирует колбэки: `on_log` → `_queue_log()`, `on_status` → `_queue_status()`

**`_queue_log()` / `_queue_status()`** (строки 164-168):
- `Clock.schedule_once(lambda _: ..., 0)` — безопасная передача из фонового потока в UI-поток
- Kivy работает в одном потоке, поэтому фоновые потоки не могут напрямую обновлять UI

**`_build_ui()`** (строки 172-233):
```
┌──────────────────────────┐
│ ⏸ Не запущен  [▶ Старт] │ ← Status bar (60dp): статус + 2 кнопки
│   [⏹ Стоп]               │
├──────────────────────────┤
│ 📋 Лог событий           │ ← Заголовок (35dp)
│ [🗑 Очистить]            │ ← Кнопка очистки
├──────────────────────────┤
│ [████████████████████]   │ ← ScrollView (85% высоты экрана)
│ [ Лог: ]                 │   ┌────────────────┐
│ [ [17:00:01] Подкл...]   │   │ Лог-записи     │
│ [ [17:00:02] Авториз...] │   │ (Label, max 200)│
│ [ ... ]                  │   └────────────────┘
│ [ ... ]                  │
├──────────────────────────┤
│ ← Назад к настройкам     │ ← Кнопка (45dp)
└──────────────────────────┘
```

**`_add_log()`** (строки 237-249):
- Создаёт `Label` с сообщением
- Добавляет в `_log_layout` (вертикальный BoxLayout внутри ScrollView)
- **Prune**: если записей > 200 — удаляет самые старые (чтобы не забивать память)

**`_clear_log()`** (строки 251-256):
- Удаляет все Label из layout
- Очищает `_log_labels`
- Вызывает `service.clear_log()`

**`_update_status()`** (строки 260-265):
- `🟢` если `running=True`, `⏸` если `False`
- Зелёный текст если работает, серый если нет
- Блокирует/разблокирует кнопки Старт/Стоп

**`_start_monitoring()`** (строки 269-275):
- Меняет текст кнопки на «⏳ Запуск…»
- Блокирует кнопку Старт, разблокирует Стоп
- Создаёт **фоновый daemon-поток** для запуска asyncio

**`_run_async()`** (строки 277-297):
- `asyncio.new_event_loop()` — создаёт новый event loop (Kivy уже использует свой)
- `loop.run_until_complete(self._service.start_monitoring())` — запускает сервис
- `try/except/finally` — ловит ошибки, закрывает loop, разблокирует кнопки через `Clock.schedule_once`

**`_stop_monitoring()`** (строки 299-304):
- `asyncio.run_coroutine_threadsafe()` — отправляет coroutine `stop_monitoring()` в event loop из другого потока
- Это корректный способ остановить async-задачи из фонового потока

**`_go_back()`** (строки 306-307):
- Переключает обратно на экран настроек

#### Блок: `MonitorApp` (строки 312-324) — Точка входа

```python
class MonitorApp(App):
    def build(self) -> ScreenManager:
        sm = ScreenManager(transition=FadeTransition(duration=0.2))
        service = MonitorService()           # Единый экземпляр сервиса

        sm.add_widget(SettingsScreen(service, name="settings"))
        sm.add_widget(MonitorScreen(name="monitor"))

        return sm
```
- `ScreenManager` — навигация между экранами
- `FadeTransition(duration=0.2)` — плавный переход (200ms fade)
- Один `MonitorService` на оба экрана — данные и состояние общие

---

### 2. `monitor_service.py` — Сервисный слой

**Это «мозг» приложения.** Координирует два async-клиента в одном event loop.

#### Блок: Импорты (строки 1-18)
```python
from aiogram import Bot, Dispatcher, types   # aiogram 2.x — Telegram Bot API
from telethon import TelegramClient, events   # Telethon — Telegram MTProto клиент
```

#### Блок: Хелперы (строки 23-28)
```python
def _timestamp() -> str:                     # [17:00:01] — для логов
    return datetime.now().strftime("%H:%M:%S")

def _truncate(text: str, length: int = 250) -> str:  # Обрезает текст до 250 символов
    return text[:length] + ("\u2026" if len(text) > length else "")
```

#### Блок: `MonitorService.__init__` (строки 36-52)
```python
self.telethon_client = None   # TelegramClient — читает каналы
self.bot = None               # aiogram Bot — отправляет уведомления
self.dp = None                # aiogram Dispatcher — маршрутизирует команды
self.is_running = False       # Флаг: мониторинг работает
self.notify_chat_id = None    # Chat ID пользователя (установится при /start)

self._on_log = None           # Колбэк для логов (из UI)
self._on_status = None        # Колбэк для статуса (из UI)

self.log_messages = []        # Внутренний буфер логов (до 500 записей)
self._tasks = set()           # asyncio.Task — задачи Telethon и бота
self._stopping = False        # Флаг: остановка по запросу
self._telethon_ready = False  # Telethon подключился
self._bot_ready = False       # Бот подключился
```

#### Блок: Валидация конфигурации (строки 84-100)
```python
def validate(self) -> tuple[bool, str]:
    cfg = self._config()
    missing = [name for name, key in [
        ("API ID", "telethon_api_id"),
        ("API Hash", "telethon_api_hash"),
        ("Номер телефона", "telethon_phone"),
        ("Токен бота", "bot_token"),
        ("Каналы", "channels"),
        ("Целевая фраза", "target_phrase"),
    ] if not cfg.get(key)]
    if missing:
        return False, f"Не заполнено: {', '.join(missing)}"
    return True, ""
```
Проверяет что все 6 полей заполнены.

#### Блок: Обработчики команд бота (строки 107-122)
```python
async def _cmd_start(self, message):
    # Запоминает chat_id пользователя
    self.notify_chat_id = message.from_user.id
    self.log(f"✅ Бот активирован для {username}")

async def _cmd_help(self, message):
    # Показывает справку: /start, /help, /status

async def _cmd_status(self, message):
    # Отвечает: 🟢 Работает / 🔴 Остановлен
```

#### Блок: Обработчик сообщений каналов (строки 126-159)
```python
async def _on_channel_message(self, event):
    text = event.message.message
    target = cfg.get("target_phrase", "").strip().lower()

    # Если фраза указана и её нет в тексте — пропускаем
    if target and target not in text.lower():
        return

    # Формируем уведомление
    alert = (
        f"🚨 <b>Найдено совпадение!</b>\n\n"
        f"📢 <b>Канал:</b> {event.chat.title}\n"
        f"📝 <b>Текст:</b> {_truncate(text)}\n"
        f"🔗 <b>Ссылка:</b> {link}"
    )

    # Отправляем боту пользователю
    if self.notify_chat_id and self.bot:
        await self.bot.send_message(chat_id=self.notify_chat_id, text=alert, parse_mode="HTML")
    else:
        self.log("⚠️ Chat ID не установлен. Отправь /start боту")
```

#### Блок: Запуск Telethon (строки 163-190)
```python
async def _run_telethon(self, cfg):
    # 1. Создаёт TelegramClient с API credentials
    self.telethon_client = TelegramClient(session_path, api_id, api_hash)

    # 2. Авторизуется по номеру телефона
    await self.telethon_client.start(phone=cfg["telethon_phone"])

    # 3. Парсит список каналов
    channels = await self._parse_channels(cfg["channels"])

    # 4. Регистрирует обработчик новых сообщений
    @self.telethon_client.on(events.NewMessage(chats=channels))
    async def handler(event):
        await self._on_channel_message(event)

    # 5. Запускает бесконечный цикл
    await self.telethon_client.run_until_disconnected()
```

#### Блок: Запуск бота (строки 194-209)
```python
async def _run_bot(self, cfg):
    # 1. Создаёт Bot и Dispatcher
    self.bot = Bot(token=cfg["bot_token"])
    self.dp = Dispatcher()

    # 2. Регистрирует обработчики команд
    self.dp.register_message_handler(self._cmd_start, commands=['start'])
    self.dp.register_message_handler(self._cmd_help, commands=['help'])
    self.dp.register_message_handler(self._cmd_status, commands=['status'])

    # 3. Проверяет токен
    await self.bot.get_me()

    # 4. Запускает polling (опрос API Telegram)
    await self.dp.start_polling(self.bot, polling_timeout=10)
```

#### Блок: Координация (строки 213-268)
```python
def _check_ready(self):
    # Если оба клиента подключились — показываем «Мониторинг активен»
    if self._telethon_ready and self._bot_ready:
        self.set_status("Мониторинг активен", True)

async def start_monitoring(self):
    # 1. Валидирует конфиг
    # 2. Создаёт 2 задачи в одном event loop:
    self._tasks = {
        asyncio.create_task(self._run_telethon(cfg)),  # Читает каналы
        asyncio.create_task(self._run_bot(cfg)),       # Обрабатывает команды бота
    }
    # 3. Ждёт пока любая задача завершится
    done, pending = await asyncio.wait(self._tasks, return
