"""Revisión y normalización explícita, con respaldo, de precios simulados."""
import json
from collections import Counter, defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import Disponibilidad, Farmacia


class Command(BaseCommand):
    help = "Unifica precios simulados por medicamento y cadena; sin --aplicar solo revisa."

    def add_arguments(self, parser):
        parser.add_argument("--aplicar", action="store_true")
        parser.add_argument("--respaldo", type=Path)

    def handle(self, *args, **options):
        if not getattr(settings, "CATALOGO_SIMULADO", False):
            raise CommandError("Solo se permite normalizar el catálogo simulado.")
        if options["aplicar"] and not options["respaldo"]:
            raise CommandError("Se requiere --respaldo para aplicar cambios.")
        with transaction.atomic():
            if options["aplicar"]:
                list(Farmacia.objects.select_for_update().order_by("pk").values_list("pk", flat=True))
            rows = list(Disponibilidad.objects.order_by("pk").values(
                "id", "medicamento_id", "sucursal_id", "sucursal__farmacia_id",
                "precio", "en_stock", "actualizado",
            ))
            groups = defaultdict(list)
            for row in rows:
                groups[row["medicamento_id"], row["sucursal__farmacia_id"]].append(row)
            changes = []
            for (med, chain), members in sorted(groups.items()):
                counts = Counter(row["precio"] for row in members)
                if len(counts) == 1:
                    continue
                # Conserva el precio más frecuente; en empate, el menor ya existente.
                price = min(counts, key=lambda value: (-counts[value], value))
                ids = [row["id"] for row in members if row["precio"] != price]
                changes.append({"medicamento_id": med, "farmacia_id": chain,
                                "precio": price, "ids": ids})
            count = sum(len(change["ids"]) for change in changes)
            self.stdout.write(f"Grupos con precios distintos: {len(changes)}; registros a ajustar: {count}.")
            if not options["aplicar"]:
                self.stdout.write("Solo revisión. Criterio: precio más frecuente por producto/cadena; empate: menor existente.")
                return
            # El respaldo se escribe antes de la primera modificación. Nunca se sobrescribe.
            backup = {"fecha": timezone.now().isoformat(), "criterio": "moda; empate: menor existente",
                      "disponibilidades": rows, "cambios": changes}
            try:
                with options["respaldo"].open("x", encoding="utf-8") as output:
                    json.dump(backup, output, ensure_ascii=False, indent=2, default=str)
            except OSError as exc:
                raise CommandError("No se pudo crear el respaldo; no se modificaron precios.") from exc
            now = timezone.now()
            for change in changes:
                Disponibilidad.objects.filter(pk__in=change["ids"]).update(precio=change["precio"], actualizado=now)
            self.stdout.write(self.style.SUCCESS(f"Precios unificados: {count}. Stock y sucursales conservados."))
