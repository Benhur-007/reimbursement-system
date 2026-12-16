"""Local development only. Read project secrets outside version control."""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LOCAL = BASE_DIR / ".local"


def secret(name):
    return (LOCAL / "keys" / name).read_text().strip()


SECRET_KEY = secret("django")
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
AUTH_USER_MODEL = "accounts.User"

INSTALLED_APPS = [
    "accounts",
    "ledger",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "ledger.views.limit_body",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# Offline migration and provisioning use the trusted owner. The test role cannot
# connect to development, even if a test accidentally targets it by name.
command = sys.argv[1] if len(sys.argv) > 1 else ""
role = {"migrate": "owner", "provision": "owner", "demo_events": "owner", "test": "tester"}.get(
    command, "app"
)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": str(LOCAL / "socket"),
        "PORT": "5432",
        "NAME": "postgres" if role == "tester" else "foundation_dev",
        "USER": f"foundation_{role}",
        "PASSWORD": secret(role),
        "TEST": {"NAME": "test_foundation"},
        "OPTIONS": {"connect_timeout": 3},
    }
}

# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "America/Vancouver"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "static/"

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "account"
LOGOUT_REDIRECT_URL = "login"
SESSION_COOKIE_AGE = 3600
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

PRIVATE_RECEIPTS = LOCAL / "receipts"
DATA_UPLOAD_MAX_NUMBER_FILES = 5
FILE_UPLOAD_MAX_MEMORY_SIZE = 16_000_000

# Trusted server configuration only. The browser cannot select a provider.
RECEIPT_EXECUTABLE = BASE_DIR / ".local" / "receipt-ocr"
RECEIPT_MODEL = os.getenv("RECEIPT_MODEL", "accurate")
RECEIPT_PROVIDER = ""
if (
    os.getenv("RECEIPT_PROVIDER", "apple_vision") == "apple_vision"
    and sys.platform == "darwin"
    and RECEIPT_MODEL in {"accurate", "fast"}
    and RECEIPT_EXECUTABLE.is_file()
    and os.access(RECEIPT_EXECUTABLE, os.X_OK)
):
    RECEIPT_PROVIDER = "ledger.recognition.apple_vision"
