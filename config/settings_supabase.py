"""Explicit PostgreSQL settings; never changes the local MariaDB connection."""
from .settings import *  # noqa: F403
from django.core.exceptions import ImproperlyConfigured

load_dotenv(BASE_DIR / ".env.supabase")
load_dotenv(BASE_DIR / ".env.storage")


def required(name):
    value = os.getenv(name, "")
    if not value.strip():
        raise ImproperlyConfigured(f"Falta configurar {name} para Supabase.")
    return value


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("SUPABASE_DB_NAME", "postgres"),
        "HOST": required("SUPABASE_DB_HOST"),
        "PORT": os.getenv("SUPABASE_DB_PORT", "5432"),
        "USER": required("SUPABASE_DB_USER"),
        "PASSWORD": required("SUPABASE_DB_PASSWORD"),
        "CONN_MAX_AGE": 0,
        "DISABLE_SERVER_SIDE_CURSORS": True,
        # ubimed is a private schema, outside Supabase's public Data API schema.
        "OPTIONS": {
            "sslmode": "require",
            "prepare_threshold": None,
            "connect_timeout": 15,
            "options": "-c search_path=ubimed",
        },
    }
}

SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_STORAGE_KEY = os.getenv("SUPABASE_STORAGE_KEY", "")
SUPABASE_STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "medicamentos")
if SUPABASE_STORAGE_KEY:
    STORAGES = {
        "default": {"BACKEND": "core.storage.SupabaseImageStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
