import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key


BASE_DIR = Path(__file__).resolve().parent.parent


def required_env(name):
    value = os.environ.get(name)
    if not value:
        raise ImproperlyConfigured(f"Ustaw zmienną środowiskową {name}.")
    return value


postgres_host = os.environ.get("DJANGO_POSTGRES_HOST")
DEBUG = os.environ.get("DJANGO_DEBUG", "0" if postgres_host else "1") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = get_random_secret_key() if DEBUG else required_env("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = [host.strip() for host in os.environ.get(
    "DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost"
).split(",") if host.strip()]
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

ROOT_URLCONF = "panel.urls"
INSTALLED_APPS = [
    "django.contrib.admin.apps.SimpleAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "panel",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "panel-demo.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    },
}
if postgres_host:
    DATABASES["default"] = {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": postgres_host,
        "PORT": os.environ.get("DJANGO_POSTGRES_PORT", "5432"),
        "NAME": os.environ.get("DJANGO_POSTGRES_DB", "postgres"),
        "USER": required_env("DJANGO_POSTGRES_USER"),
        "PASSWORD": required_env("DJANGO_POSTGRES_PASSWORD"),
        "DISABLE_SERVER_SIDE_CURSORS": True,
        "OPTIONS": {"sslmode": os.environ.get("DJANGO_POSTGRES_SSLMODE", "require")},
    }

SUPABASE_STORAGE_URL = os.environ.get("SUPABASE_STORAGE_URL", "")
SUPABASE_STORAGE_BUCKET = os.environ.get("SUPABASE_STORAGE_BUCKET", "inspection-photos")
SUPABASE_STORAGE_SECRET_KEY = required_env("SUPABASE_STORAGE_SECRET_KEY") if SUPABASE_STORAGE_URL else ""
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "pl"
TIME_ZONE = "Europe/Warsaw"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"
