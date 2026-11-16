"""Private object storage for medicine images; credentials stay on the server."""
from functools import cached_property
from io import BytesIO
from uuid import uuid4

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_BYTES = 3 * 1024 * 1024


@deconstructible
class SupabaseImageStorage(Storage):
    @cached_property
    def client(self):
        from supabase import create_client
        if not settings.SUPABASE_URL or not settings.SUPABASE_STORAGE_KEY:
            raise ImproperlyConfigured("Falta configurar el almacenamiento privado de imágenes.")
        return create_client(settings.SUPABASE_URL, settings.SUPABASE_STORAGE_KEY)

    @property
    def bucket(self):
        return self.client.storage.from_(settings.SUPABASE_STORAGE_BUCKET)

    def get_available_name(self, name, max_length=None):
        # _save generates a UUID after identifying the real image format.
        return name

    def _save(self, name, content):
        data = content.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            raise ValidationError("La imagen debe pesar como máximo 3 MB.")
        try:
            with Image.open(BytesIO(data)) as image:
                image_format = image.format
                if image_format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValidationError("Usa una imagen PNG, JPEG o WebP.")
                image.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
            raise ValidationError("El archivo no es una imagen válida.") from error
        extensions = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}
        types = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
        object_name = f"medicamentos/{uuid4().hex}.{extensions[image_format]}"
        self.bucket.upload(object_name, data, {"content-type": types[image_format], "upsert": "false"})
        return object_name

    def _open(self, name, mode="rb"):
        if mode not in {"r", "rb"}:
            raise ValueError("Las imágenes se abren solo para lectura.")
        return ContentFile(self.bucket.download(name), name=name)

    def url(self, name):
        if not name:
            return ""
        key = f"ubimed-image-url:{settings.SUPABASE_STORAGE_BUCKET}:{name}"
        signed_url = cache.get(key)
        if signed_url is None:
            result = self.bucket.create_signed_url(name, 3600)
            signed_url = result.get("signedURL") or result.get("signedUrl")
            if not signed_url:
                raise ValueError("No se pudo obtener la imagen del almacenamiento.")
            cache.set(key, signed_url, 3000)
        return signed_url

    def exists(self, name):
        folder, _, filename = name.rpartition("/")
        return any(item.get("name") == filename for item in self.bucket.list(folder, {"search": filename, "limit": 100}))

    def delete(self, name):
        if name:
            self.bucket.remove([name])
            cache.delete(f"ubimed-image-url:{settings.SUPABASE_STORAGE_BUCKET}:{name}")
