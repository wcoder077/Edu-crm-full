"""Settings for the test suite only.

Separate from dev so that speed shortcuts taken here can never affect a
running server.
"""

from .dev import *

# PBKDF2 runs 1 000 000 iterations by design — excellent for real passwords,
# ruinous for a suite that creates a few hundred users. MD5 is acceptable
# HERE and nowhere else: this module is never used to serve requests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Tests must never reach Telegram or any other real provider.
NOTIFICATION_BACKEND = "apps.users.notifications.ConsoleBackend"
TELEGRAM_BOT_TOKEN = ""
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# LocMem is per-process and gets cleared between tests by the conftest fixture.
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}
