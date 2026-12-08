"""
Django settings for the MendMate project.

Secrets (SECRET_KEY, DATABASE_URL, and Supabase Storage credentials)
are read from a .env file, which is NOT pushed to GitHub.
"""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.contrib.messages import constants as message_constants
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


# ---- Security and environment settings ----

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "SECRET_KEY is missing. Copy .env.example to .env and fill it in."
    )

DEBUG = os.environ.get("DEBUG", "False").lower() in ("1", "true", "yes")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        "ALLOWED_HOSTS", "localhost,127.0.0.1"
    ).split(",")
    if host.strip()
]

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

RENDER_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME")

if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
    CSRF_TRUSTED_ORIGINS.append(f"https://{RENDER_HOST}")


# ---- Applications ----

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "accounts",
    "tasks",
    "chat",
    "notifications",
    "axes",
]


# ---- Middleware ----

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]


# ---- Authentication ----

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

AUTH_USER_MODEL = "accounts.User"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"


# ---- URLs and templates ----

ROOT_URLCONF = "mendmate.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "notifications.context_processors.notification_counts",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "mendmate.wsgi.application"


# ---- Database: PostgreSQL / Supabase ----

DATABASE_URL = os.environ.get("DATABASE_URL", "")

if not DATABASE_URL:
    raise ImproperlyConfigured(
        "DATABASE_URL is missing. Put your Supabase/PostgreSQL "
        "connection string in the .env file."
    )

DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
    )
}

if DATABASES["default"]["ENGINE"].endswith("postgresql"):
    DATABASES["default"].setdefault("OPTIONS", {})

    if "localhost" not in DATABASE_URL and "127.0.0.1" not in DATABASE_URL:
        DATABASES["default"]["OPTIONS"]["sslmode"] = "require"


# ---- Password validation ----

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        )
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        )
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        )
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        )
    },
]


# ---- Messages ----

MESSAGE_TAGS = {
    message_constants.DEBUG: "info",
    message_constants.INFO: "info",
    message_constants.SUCCESS: "success",
    message_constants.WARNING: "warning",
    message_constants.ERROR: "error",
}


# ---- Language and timezone ----

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Manila"

USE_I18N = True
USE_TZ = True


# ---- Static files: WhiteNoise ----

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

STATIC_ROOT.mkdir(exist_ok=True)

WHITENOISE_USE_FINDERS = True


# ---- Media files: Supabase Storage ----

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

SUPABASE_STORAGE_BUCKET = os.environ.get(
    "SUPABASE_STORAGE_BUCKET",
    "MendMate-media",
).strip()

SUPABASE_S3_ENDPOINT_URL = os.environ.get(
    "SUPABASE_S3_ENDPOINT_URL",
    "",
).strip()

SUPABASE_S3_REGION = os.environ.get(
    "SUPABASE_S3_REGION",
    "",
).strip()

SUPABASE_S3_ACCESS_KEY_ID = os.environ.get(
    "SUPABASE_S3_ACCESS_KEY_ID",
    "",
).strip()

SUPABASE_S3_SECRET_ACCESS_KEY = os.environ.get(
    "SUPABASE_S3_SECRET_ACCESS_KEY",
    "",
).strip()

SUPABASE_PUBLIC_MEDIA_URL = os.environ.get(
    "SUPABASE_PUBLIC_MEDIA_URL",
    "",
).strip().rstrip("/")


# Check whether all Supabase Storage settings are provided.

SUPABASE_STORAGE_CONFIGURED = all([
    SUPABASE_STORAGE_BUCKET,
    SUPABASE_S3_ENDPOINT_URL,
    SUPABASE_S3_REGION,
    SUPABASE_S3_ACCESS_KEY_ID,
    SUPABASE_S3_SECRET_ACCESS_KEY,
    SUPABASE_PUBLIC_MEDIA_URL,
])


# Require Supabase Storage credentials on Render.
# This prevents production from silently falling back to temporary storage.

if RENDER_HOST and not SUPABASE_STORAGE_CONFIGURED:
    raise ImproperlyConfigured(
        "Supabase Storage environment variables are missing in Render."
    )


if SUPABASE_STORAGE_CONFIGURED:

    # Remove the scheme because django-storages adds https:// itself.
    SUPABASE_PUBLIC_MEDIA_DOMAIN = (
        SUPABASE_PUBLIC_MEDIA_URL
        .removeprefix("https://")
        .removeprefix("http://")
    )

    DEFAULT_STORAGE = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "access_key": SUPABASE_S3_ACCESS_KEY_ID,
            "secret_key": SUPABASE_S3_SECRET_ACCESS_KEY,
            "bucket_name": SUPABASE_STORAGE_BUCKET,
            "endpoint_url": SUPABASE_S3_ENDPOINT_URL,
            "region_name": SUPABASE_S3_REGION,

            "addressing_style": "path",
            "signature_version": "s3v4",

            "querystring_auth": False,
            "file_overwrite": False,
            "default_acl": None,

            "custom_domain": SUPABASE_PUBLIC_MEDIA_DOMAIN,
            "url_protocol": "https:",
        },
    }

else:

    # Local development fallback.
    DEFAULT_STORAGE = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    }


# Keep static files on WhiteNoise.
# Only uploaded media files use Supabase Storage.

STORAGES = {
    "default": DEFAULT_STORAGE,
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}


# ---- Default primary key ----

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ---- Production security settings ----

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True


# ---- Login rate limiting: django-axes ----

AXES_FAILURE_LIMIT = 5

AXES_COOLOFF_TIME = timedelta(minutes=15)

AXES_LOCKOUT_PARAMETERS = [
    ["username", "ip_address"],
]

AXES_RESET_ON_SUCCESS = True

AXES_ENABLE_ADMIN = True