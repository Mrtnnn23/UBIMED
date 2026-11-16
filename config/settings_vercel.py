"""Production settings for Vercel; secrets are supplied by environment variables."""
from .settings_supabase import *  # noqa: F403

DEBUG = False
SECRET_KEY = required("SECRET_KEY")
if len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("SECRET_KEY debe ser una clave de produccion segura.")
required("SUPABASE_URL")
required("SUPABASE_STORAGE_KEY")

ALLOWED_HOSTS = [host.strip() for host in os.getenv("ALLOWED_HOSTS", "").split(",") if host.strip()]
for variable in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
    host = os.getenv(variable, "").strip()
    if host and host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(host)
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Falta el dominio permitido para la publicacion.")
CSRF_TRUSTED_ORIGINS = ["https://" + host for host in ALLOWED_HOSTS if host != "*"]
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
