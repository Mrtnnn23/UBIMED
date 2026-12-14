import json
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core.models import Disponibilidad, Farmacia, Medicamento, Sucursal


class PreciosCadenaTests(TestCase):
    def setUp(self):
        self.chain = Farmacia.objects.create(nombre="Cadena A")
        other_chain = Farmacia.objects.create(nombre="Cadena B")
        self.med = Medicamento.objects.create(nombre="Paracetamol", concentracion="500 mg", presentacion="16 comprimidos")
        self.other_med = Medicamento.objects.create(nombre="Paracetamol", concentracion="500 mg", presentacion="40 comprimidos")
        self.branches = [Sucursal.objects.create(farmacia=self.chain, nombre=str(i), direccion="Prueba") for i in range(3)]
        self.offers = [Disponibilidad.objects.create(medicamento=self.med, sucursal=b, precio=2000, en_stock=i != 1) for i, b in enumerate(self.branches)]
        b = Sucursal.objects.create(farmacia=other_chain, nombre="Otra", direccion="Prueba")
        self.other_chain_offer = Disponibilidad.objects.create(medicamento=self.med, sucursal=b, precio=2100)
        self.other_product_offer = Disponibilidad.objects.create(medicamento=self.other_med, sucursal=self.branches[0], precio=5000)

    def test_edit_price_updates_only_same_product_and_chain(self):
        self.offers[0].precio = 2200
        self.offers[0].save(update_fields=["precio"])
        self.assertEqual(list(Disponibilidad.objects.filter(pk__in=[o.pk for o in self.offers]).order_by("pk").values_list("precio", "en_stock")), [(2200, True), (2200, False), (2200, True)])
        self.other_chain_offer.refresh_from_db()
        self.other_product_offer.refresh_from_db()
        self.assertEqual(self.other_chain_offer.precio, 2100)
        self.assertEqual(self.other_product_offer.precio, 5000)

    def test_new_branch_inherits_price_and_stock_remains_local(self):
        branch = Sucursal.objects.create(farmacia=self.chain, nombre="Nueva", direccion="Prueba")
        offer = Disponibilidad.objects.create(medicamento=self.med, sucursal=branch, precio=999, en_stock=False)
        self.assertEqual(offer.precio, 2000)
        offer.precio = 12  # Un objeto antiguo no debe propagar precio al editar solo stock.
        offer.en_stock = True
        offer.save(update_fields=["en_stock"])
        offer.refresh_from_db()
        self.assertEqual(offer.precio, 2000)
        self.assertTrue(offer.en_stock)

    def test_normalization_has_dry_run_backup_mode_and_preserves_stock(self):
        Disponibilidad.objects.filter(pk=self.offers[2].pk).update(precio=2300)
        output = StringIO()
        call_command("unificar_precios_cadena", stdout=output)
        self.offers[2].refresh_from_db()
        self.assertEqual(self.offers[2].precio, 2300)
        self.assertIn("registros a ajustar: 1", output.getvalue())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"respaldo.json"
            call_command("unificar_precios_cadena", aplicar=True, respaldo=path, stdout=StringIO())
            backup = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(next(r for r in backup["disponibilidades"] if r["id"] == self.offers[2].pk)["precio"], 2300)
            self.offers[2].refresh_from_db()
            self.assertEqual(self.offers[2].precio, 2000)
            self.assertTrue(self.offers[2].en_stock)
            with self.assertRaises(CommandError):
                call_command("unificar_precios_cadena", aplicar=True, respaldo=path, stdout=StringIO())

    def test_tie_keeps_lowest_existing_price_and_requires_backup(self):
        for offer,price in zip(self.offers, [2000, 2100, 2200]):
            Disponibilidad.objects.filter(pk=offer.pk).update(precio=price)
        with self.assertRaises(CommandError):
            call_command("unificar_precios_cadena", aplicar=True)
        with tempfile.TemporaryDirectory() as tmp:
            call_command("unificar_precios_cadena", aplicar=True, respaldo=Path(tmp)/"respaldo.json", stdout=StringIO())
        self.assertEqual(set(Disponibilidad.objects.filter(pk__in=[o.pk for o in self.offers]).values_list("precio", flat=True)), {2000})
