"""One-time import into an empty, private PostgreSQL schema."""
import json
from pathlib import Path

from django.apps import apps
from django.core import serializers
from django.core.management import BaseCommand, CommandError, call_command
from django.db import connection, transaction


class Command(BaseCommand):
    help = "Importa una exportacion de UBIMED en un esquema PostgreSQL vacio. Nunca modifica MariaDB."

    def add_arguments(self, parser):
        parser.add_argument("fixture", type=Path)
        parser.add_argument("--verificar", action="store_true", help="Solo compara los datos ya importados.")

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("Usa --settings=config.settings_supabase. Se rechazo cualquier operacion en MariaDB.")
        fixture = options["fixture"].resolve()
        records = json.loads(fixture.read_text(encoding="utf-8"))
        expected = {}
        allowed = {"core.farmacia", "core.sucursal", "core.medicamento", "core.disponibilidad", "core.favorito", "auth.user", "auth.group"}
        for record in records:
            if record["model"] not in allowed:
                raise CommandError("La exportacion incluye un modelo no previsto; revisar antes de importar.")
            expected.setdefault(record["model"], []).append(record)
        if not options["verificar"]:
            with connection.cursor() as cursor:
                cursor.execute("SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'ubimed'")
                if cursor.fetchall():
                    raise CommandError("El esquema ubimed ya contiene tablas. No se sobrescribieron datos; usa --verificar si ya importaste.")
                cursor.execute("CREATE SCHEMA IF NOT EXISTS ubimed AUTHORIZATION CURRENT_USER")
                cursor.execute("REVOKE ALL ON SCHEMA ubimed FROM PUBLIC")
                for role in ("anon", "authenticated"):
                    cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role])
                    if cursor.fetchone():
                        cursor.execute(f'REVOKE ALL ON SCHEMA ubimed FROM "{role}"')
            call_command("migrate", interactive=False, verbosity=1)
            with transaction.atomic():
                call_command("loaddata", str(fixture), verbosity=1)
                self.verify(expected, allowed)
        else:
            self.verify(expected, allowed)
        self.stdout.write(self.style.SUCCESS("Importacion verificada: datos y hashes de usuarios coinciden con la exportacion."))

    def verify(self, expected, allowed):
        for label in sorted(allowed):
            model = apps.get_model(label)
            actual = json.loads(serializers.serialize("json", model._base_manager.order_by("pk"), use_natural_foreign_keys=True))
            wanted = expected.get(label, [])
            if sorted(actual, key=lambda r: r["pk"]) != sorted(wanted, key=lambda r: r["pk"]):
                raise CommandError(f"Los datos de {label} no coinciden con la exportacion.")
            self.stdout.write(f"{label}: {len(actual)} registros verificados")
