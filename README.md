# Telegram Monitor — Android App

Android-приложение для мониторинга Telegram-каналов на наличие определённой фразы.

## Что умеет

- ⚙️ Настройки прямо в приложении (API ID, Hash, каналы, фраза)
- 📡 Фоновый мониторинг каналов через MTProto
- 🔔 Уведомления о совпадениях в логе приложения
- 📋 Лог событий в реальном времени
- 🌙 Тёмная тема
- 💾 Экспорт/импорт конфига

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
pkg install python git

# Установи зависимости
pip install telethon kivy

# Скопируй файлы проекта в Termux
# Запусти: python main.py
```

## Структура проекта

```
./
├── main.py              # Kivy-приложение (UI)
├── config.py            # Сохранение настроек (JSON)
├── monitor_service.py   # Логика мониторинга (Telethon MTProto)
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
│                    │ Telethon    │   │
│                    │ (MTProto)   │   │
│                    └──────────────┘   │
└──────────────────────────────────────┘
```

## Настройка

1. Запусти приложение
2. Перейди в **Настройки**
3. Заполни поля:
   - **API ID** и **API Hash** → [my.telegram.org](https://my.telegram.org)
   - **Номер телефона** → твой номер для авторизации
   - **Пароль (2FA)** → если установлен в Telegram
   - **Каналы** → через запятую, без @ (например: `chan1,chan2,chan3`)
   - **Целевая фраза** → что искать в постах
4. Нажми **💾 Сохранить**
5. Перейди в **Мониторинг** → **▶ Старт**
6. При первом запуске введи код из Telegram

## Возможные проблемы

| Проблема | Решение |
|----------|---------|
| Сборка падает с ошибкой NDK | Попробуй `android.ndk = 23b` |
| Приложение крашится при старте | Проверь лог: `adb logcat \| grep python` |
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
каталоге приложения; экспорт может содержать пароль 2FA, поэтому
его нельзя передавать третьим лицам.

На Android импорт открывает системный `ACTION_OPEN_DOCUMENT` и копирует
выбранный JSON во внутреннее хранилище приложения перед проверкой.

Лог событий сохраняется в файл `monitor.log` во внутреннем каталоге приложения.
