from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from pymongo.errors import ServerSelectionTimeoutError

from core import reportes
from core.models import Medicamento, Farmacia, Sucursal, Disponibilidad


class ReportesTests(TestCase):
    def setUp(self):
        self.med = Medicamento.objects.create(nombre="Paracetamol", concentracion="500 mg")
        self.user = get_user_model().objects.create_user(username="reportante", password="Prueba12345!")
        self.staff = get_user_model().objects.create_user(username="revisor", password="Prueba12345!", is_staff=True)
        self.url = reverse("reportar_problema", args=[self.med.pk])
        self.datos = {"tipo": "precio", "descripcion": "El precio informado necesita revisión."}

    def test_se_exige_sesion_y_staff_para_leer_y_actualizar(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.user)
        with patch("core.reportes._coleccion") as mongo:
            self.assertEqual(self.client.get(reverse("panel_reportes")).status_code, 403)
            self.assertEqual(self.client.post(reverse("revisar_reporte", args=[uuid4()])).status_code, 403)
            mongo.assert_not_called()

    @patch("core.reportes._coleccion")
    def test_envio_guarda_documento_sin_cuenta_ni_email(self, mongo):
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.datos)
        self.assertRedirects(response, reverse("catalogo"))
        doc = mongo.return_value.insert_one.call_args.args[0]
        self.assertEqual(doc["medicamento"]["id"], self.med.pk)
        self.assertEqual(doc["estado"], "pendiente")
        self.assertNotIn("usuario", doc)
        self.assertNotIn("email", doc)

    @patch("core.reportes._coleccion")
    def test_validacion_no_envia_datos_invalidos(self, mongo):
        self.client.force_login(self.user)
        for datos in ({"tipo": "$ne", "descripcion": "Descripción suficientemente larga"},
                      {"tipo": "stock", "descripcion": "x"},
                      {"tipo": "precio", "descripcion": "x" * 1001}):
            self.assertEqual(self.client.post(self.url, datos).status_code, 200)
        mongo.assert_not_called()

    @patch("core.reportes._coleccion")
    def test_sucursal_debe_corresponder_al_medicamento(self, mongo):
        farmacia = Farmacia.objects.create(nombre="Cadena de prueba")
        sucursal = Sucursal.objects.create(farmacia=farmacia, nombre="Sucursal de prueba", direccion="Dirección de prueba")
        self.client.force_login(self.user)
        datos = dict(self.datos, sucursal=sucursal.pk)
        self.assertEqual(self.client.post(self.url, datos).status_code, 200)
        mongo.assert_not_called()
        Disponibilidad.objects.create(medicamento=self.med, sucursal=sucursal, precio=2000)
        self.assertEqual(self.client.post(self.url, datos).status_code, 302)
        self.assertEqual(mongo.return_value.insert_one.call_args.args[0]["sucursal"]["cadena"], farmacia.nombre)

    @patch("core.reportes._coleccion")
    def test_caida_mongo_no_simula_guardado_y_conserva_texto(self, mongo):
        mongo.return_value.insert_one.side_effect = ServerSelectionTimeoutError("dato privado")
        self.client.force_login(self.user)
        response = self.client.post(self.url, self.datos)
        self.assertContains(response, "No pudimos guardar", status_code=503)
        self.assertContains(response, self.datos["descripcion"], status_code=503)
        self.assertNotContains(response, "dato privado", status_code=503)

    @override_settings(MONGODB_URI="")
    def test_sin_configuracion_falla_de_forma_controlada(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("panel_reportes")).status_code, 503)

    @patch("core.reportes._coleccion")
    def test_lectura_escapa_html_y_actualizacion_es_post(self, mongo):
        identificador = str(uuid4())
        mongo.return_value.find.return_value.sort.return_value.limit.return_value = [{
            "_id": identificador, "medicamento": {"nombre": "Paracetamol"},
            "tipo": "precio", "descripcion": "<script>alert(1)</script>", "estado": "pendiente",
        }]
        mongo.return_value.update_one.return_value = SimpleNamespace(modified_count=1)
        self.client.force_login(self.staff)
        response = self.client.get(reverse("panel_reportes"))
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")
        url = reverse("revisar_reporte", args=[identificador])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 302)
        filtros, cambio = mongo.return_value.update_one.call_args.args
        self.assertEqual(filtros, {"_id": identificador, "estado": "pendiente"})
        self.assertEqual(cambio["$set"]["estado"], "revisado")

    @patch("core.reportes._coleccion")
    def test_csrf_obligatorio_en_envio_y_revision(self, mongo):
        cliente = Client(enforce_csrf_checks=True)
        cliente.force_login(self.staff)
        self.assertEqual(cliente.post(self.url, self.datos).status_code, 403)
        self.assertEqual(cliente.post(reverse("revisar_reporte", args=[uuid4()])).status_code, 403)
        mongo.assert_not_called()
