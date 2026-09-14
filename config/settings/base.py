"""Settings shared by every environment.

Never import this module directly — use config.settings.dev or
config.settings.prod, which import * from here and then override.
"""

from datetime import timedelta
from pathlib import Path

import environ

# BASE_DIR points at the repository root (the folder holding manage.py).
# __file__ = config/settings/base.py  ->  3 parents up = project root.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

# --- Security -------------------------------------------------------------
# No default value on purpose: if SECRET_KEY is missing the project must
# refuse to start rather than silently run with a guessable key.
SECRET_KEY = env("SECRET_KEY")

# DEBUG and ALLOWED_HOSTS are deliberately NOT set here — each environment
# must state its own value, so production can never inherit DEBUG = True.

# --- Applications ---------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    # Needed because SIMPLE_JWT uses BLACKLIST_AFTER_ROTATION: without this
    # app a rotated refresh token stays valid forever.
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "corsheaders",
    "drf_spectacular",
]

LOCAL_APPS = [
    "apps.common",
    "apps.users",
    "apps.courses",
    "apps.groups",
    "apps.attendance",
    "apps.payments",
    "apps.applications",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  # must run before CommonMiddleware
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Database -------------------------------------------------------------
# One DATABASE_URL string instead of five separate settings: it is what
# every hosting provider hands you, and it keeps credentials out of the repo.
DATABASES = {
    "default": env.db("DATABASE_URL"),
}
# Reuse a connection for 60s instead of opening a new one per request.
DATABASES["default"]["CONN_MAX_AGE"] = 60

# --- Auth -----------------------------------------------------------------
# Set BEFORE the first migration. Swapping AUTH_USER_MODEL later means
# rebuilding the database, so this line is decided once, at project start.
AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- DRF ------------------------------------------------------------------
REST_FRAMEWORK = {
    # JWT only. SessionAuthentication is left out of the API on purpose:
    # the React client is a separate origin, and sessions would drag CSRF
    # handling into every request.
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    # Deny by default. A view that forgets its permission_classes stays
    # closed instead of leaking data.
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.DefaultPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    # ScopedRateThrottle only fires on views that declare throttle_scope,
    # so it is safe as a global default.
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    # Generates the OpenAPI schema the React client is built against.
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_RATES": {
        # Login and password-reset endpoints get their own scopes in step 3.
        "login": "10/min",
        "password_reset": "5/hour",
        # Public lead form: enough for a real visitor, not enough to spam.
        "application": "5/hour",
    },
}

SIMPLE_JWT = {
    # Short access token: a stolen token stops working quickly.
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Edu CRM API",
    "DESCRIPTION": "Learning center management system.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    # Six models have a `status` field with different choices. Naming each
    # one keeps the generated TypeScript types readable.
    "ENUM_NAME_OVERRIDES": {
        "UserRoleEnum": "apps.common.enums.USER_ROLE_CHOICES",
        "GroupStatusEnum": "apps.common.enums.GROUP_STATUS_CHOICES",
        "EnrollmentStatusEnum": "apps.common.enums.ENROLLMENT_STATUS_CHOICES",
        "LessonStatusEnum": "apps.common.enums.LESSON_STATUS_CHOICES",
        "AttendanceStatusEnum": "apps.common.enums.ATTENDANCE_STATUS_CHOICES",
        "ApplicationStatusEnum": "apps.common.enums.APPLICATION_STATUS_CHOICES",
        "ApplicationSourceEnum": "apps.common.enums.APPLICATION_SOURCE_CHOICES",
        "PaymentMethodEnum": "apps.common.enums.PAYMENT_METHOD_CHOICES",
    },
}

# --- Billing --------------------------------------------------------------
# Days after the 1st of the month by which an invoice must be paid.
INVOICE_DUE_DAYS = 5

# --- Password reset (SMS) -------------------------------------------------
PASSWORD_RESET_CODE_LENGTH = 6
PASSWORD_RESET_CODE_TTL = timedelta(minutes=10)
# A 6-digit code has a million combinations; 5 tries plus the throttle above
# is what makes that enough.
PASSWORD_RESET_MAX_ATTEMPTS = 5
# Delivery channel for reset codes and reminders. Swapping this for an SMS
# backend later changes nothing at the call sites.
NOTIFICATION_BACKEND = env(
    "NOTIFICATION_BACKEND", default="apps.users.notifications.ConsoleBackend"
)

# --- Telegram bot ---------------------------------------------------------
# From @BotFather. Empty in environments that do not run the bot; the
# backend and the runbot command both fail loudly rather than silently.
TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN", default="")

# --- I18N / time ----------------------------------------------------------
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
# Store everything in UTC, convert on display. Attendance and payments are
# timestamped data — mixing naive local times would break reporting.
USE_TZ = True

# --- Static / media -------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
