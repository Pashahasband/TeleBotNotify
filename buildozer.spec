[app]

# (str) Title of your application
title = Telegram Monitor

# (str) Package name
package.name = tgmonitor

# (str) Package domain (needed for android/iOS packaging)
package.domain = org.tgmonitor

# (str) Source code where the main.py live
source.dir = .

# (list) Source files to include (let empty to include all the files)
source.include_exts = py,json

# (list) Application requirements
# Comma-separated: python3 + package names (versions handled by p4a)
requirements = python3,kivy==2.3.0,plyer==2.1.0,telethon==1.36.0,pyaes==1.6.1,pyasn1==0.6.0,rsa==4.9,aiogram==2.25.1,aiohttp==3.9.5,attrs==23.2.0,babel==2.14.0,certifi==2024.7.4,yarl==1.9.4,aiosignal==1.3.1,frozenlist==1.4.1,multidict==6.0.5,magic-filter==1.0.12

# (str) Supported orientation
orientation = portrait

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (list) Permissions
android.permissions = INTERNET,ACCESS_NETWORK_STATE,READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE

# (int) Target Android API
android.api = 34

# (int) Minimum API your APK will support.
android.minapi = 21

# (str) Android NDK version to use
android.ndk = 25b

# (str) The Android arch to build for
android.archs = arm64-v8a,armeabi-v7a

# (bool) Use python-storage (don't bundle Python)
python.storage = False

# (str) Android logcat filters
logcat.tags = *:D

# (int) Android package source version
version = 0.2.1

# (str) Comment
comment = Мониторинг Telegram-каналов

# (list) Author information
author = Your Name <your@email.com>

# ── python-for-android configuration ────────────────────────────────────────

# Use release-2024.01.21 (stable, Python 3.11)
p4a.source = https://github.com/kivy/python-for-android.git
p4a.branch = release-2024.01.21

# Non-interactive, reproducible build
android.accept_sdk_license = True

# Exclude build artifacts and non-Python dirs
source.exclude_dirs = \
    .git \
    .github \
    .buildozer \
    __pycache__ \
    bin
