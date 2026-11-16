"""Local demonstration with fictional data, independent of all real services."""
from .settings import *  # noqa: F403

DEBUG = True
SECRET_KEY = "django-insecure-ubimed-demostracion-local-no-produccion"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "demo.sqlite3"}}
ALLOW_DEMO_DATA = True
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
