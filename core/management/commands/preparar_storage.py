from django.conf import settings
from django.core.management import BaseCommand, CommandError
from core.storage import MAX_IMAGE_BYTES, SupabaseImageStorage


class Command(BaseCommand):
    help = "Crea o verifica el bucket privado de imagenes, sin modificar tablas de datos."

    def handle(self, *args, **options):
        storage = SupabaseImageStorage()
        bucket_name = settings.SUPABASE_STORAGE_BUCKET
        try:
            buckets = storage.client.storage.list_buckets()
            found = next((item for item in buckets if item.id == bucket_name), None)
            if found:
                if found.public:
                    raise CommandError("El bucket existente es publico. Revisar antes de continuar; no se cambiaron sus permisos.")
                self.stdout.write("Bucket privado existente verificado.")
            else:
                storage.client.storage.create_bucket(bucket_name, options={
                    "public": False, "file_size_limit": MAX_IMAGE_BYTES,
                    "allowed_mime_types": ["image/png", "image/jpeg", "image/webp"],
                })
                self.stdout.write(self.style.SUCCESS("Bucket privado de imagenes creado."))
        except CommandError:
            raise
        except Exception as error:
            raise CommandError("No se pudo preparar Storage. Revisar la clave privada y el acceso al servicio.") from None
