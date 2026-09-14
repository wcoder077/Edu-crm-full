from .base import *

DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# Explicit whitelist, not CORS_ALLOW_ALL_ORIGINS. Even in development,
# getting used to an allow-list avoids shipping a wide-open API later.
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",   # Vite dev server
    "http://127.0.0.1:5173",
]
CORS_ALLOW_CREDENTIALS = True

# Print password-reset emails to the terminal instead of sending them.
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Reset codes go to the log by default. Set NOTIFICATION_BACKEND in .env to
# apps.users.notifications.TelegramBackend once the bot token is in place.
