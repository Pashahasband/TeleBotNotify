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
# kivy installed via pip to avoid libthorvg dependency issue in p4a recipe
requirements = python3,telethon==1.36.0,aiogram==3.10.0,aiohttp==3.9.5,certifi==2024.7.4,yarl==1.9.4,aiosignal==1.3.1,frozenlist==1.4.1,multidict==6.0.5

# Install kivy via pip (not p4a recipe) to avoid libthorvg build failure
p4a.pip = kivy==2.3.0

# (str) Supported orientation
orientation = portrait

# (bool) Indicate if the application should be fullscreen or not
fullscreen = 0

# (list) Permissions
android.permissions = INTERNET,ACCESS_NETWORK_STATE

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
version = 0.2.0

# (str) Comment
comment = Мониторинг Telegram-каналов

# (list) Author information
author = Your Name <your@email.com>

# ── python-for-android configuration ────────────────────────────────────────

# Use the latest develop branch (most bug fixes)
p4a.source = https://github.com/kivy/python-for-android.git
p4a.branch = develop

# Use Python 3.11 (p4a develop defaults to 3.14 which lacks prebuilt wheels for telethon)
p4a.python_version = 3.11

# Custom kivy recipe without libthorvg dependency
p4a.local_recipes = .

# Non-interactive, reproducible build
android.accept_sdk_license = True

# Exclude build artifacts and non-Python dirs
source.exclude_dirs = \
    .git \
    .github \
    .buildozer \
    __pycache__ \
    bin
