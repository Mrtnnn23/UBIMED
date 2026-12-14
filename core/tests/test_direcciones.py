import json
from unittest.mock import Mock, patch
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from core.geocoding import buscar_direccion, GeocodingUnavailable
from core.models import Disponibilidad, Farmacia, Medicamento, Sucursal


class BusquedaDireccionTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_provider_coordinates_country_and_cache(self):
        payload = {"features": [
            {"properties": {"name": "Lugar público", "city": "Santiago", "countrycode": "CL"}, "geometry": {"coordinates": [-70.65, -33.44]}},
            {"properties": {"name": "Otro país", "countrycode": "AR"}, "geometry": {"coordinates": [-58.4, -34.6]}},
            {"properties": {"name": "Inválido", "city": "Santiago", "countrycode": "CL"}, "geometry": {"coordinates": [None, "nan"]}},
        ]}
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps(payload).encode()
        with patch("core.geocoding.urlopen", return_value=response) as fetch:
            result = buscar_direccion("Lugar público Santiago")
            self.assertEqual(len(result), 1)
            self.assertEqual((result[0]["lat"], result[0]["lon"]), (-33.44, -70.65))
            self.assertTrue(result[0]["aproximada"])
            self.assertEqual(buscar_direccion("Lugar público Santiago"), result)
            self.assertEqual(fetch.call_count, 1)
            self.assertIn("countrycode=CL", fetch.call_args.args[0].full_url)

    @patch("core.views.buscar_direccion")
    def test_endpoint_validation_rate_limit_and_response(self, search):
        search.return_value = [{"label": "Lugar público, Santiago, Chile", "lat": -33.44, "lon": -70.65, "aproximada": True}]
        self.assertEqual(self.client.get("/direcciones/", {"q": "ab"}).status_code, 400)
        self.assertEqual(self.client.get("/direcciones/", {"q": "x" * 251}).status_code, 400)
        search.assert_not_called()
        response = self.client.get("/direcciones/", {"q": "Lugar público Santiago"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["resultados"], search.return_value)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.get("/direcciones/", {"q": "Otro lugar Santiago"}).status_code, 429)
        self.assertEqual(self.client.post("/direcciones/").status_code, 405)

    @patch("core.views.buscar_direccion", side_effect=GeocodingUnavailable)
    def test_unavailable_and_no_results(self, search):
        response = self.client.get("/direcciones/", {"q": "Lugar público Santiago"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("error", response.json())
        cache.clear()
        search.side_effect = None
        search.return_value = []
        self.assertEqual(self.client.get("/direcciones/", {"q": "Lugar inexistente"}).json(), {"resultados": []})

    def test_invalid_provider_response_becomes_controlled_failure(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = b"not json"
        with patch("core.geocoding.urlopen", return_value=response), self.assertRaises(GeocodingUnavailable):
            buscar_direccion("Lugar público Santiago")


class OrdenDesdeDireccionTests(TestCase):
    def setUp(self):
        chain = Farmacia.objects.create(nombre="Cadena")
        self.med = Medicamento.objects.create(nombre="Producto")
        for label, lat in [("Norte", -33.4), ("Sur", -33.6)]:
            branch = Sucursal.objects.create(farmacia=chain, nombre=label, direccion="Prueba", latitud=lat, longitud=-70.7)
            Disponibilidad.objects.create(medicamento=self.med, sucursal=branch, precio=2000)

    def test_manual_origin_changes_order_distances_and_maps_and_survives_filters(self):
        args = {"lat": "-33.6", "lon": "-70.7", "origen": "Punto público sur, Santiago", "orden": "distancia", "q": "Producto", "stock": "1"}
        response = self.client.get("/medicamentos/", args)
        offers = response.context["medicamentos"][0].ofertas
        self.assertEqual(offers[0].sucursal.nombre, "Sur")
        self.assertAlmostEqual(offers[0].distancia, 0)
        self.assertContains(response, "Distancias desde: Punto público sur, Santiago")
        self.assertContains(response, 'name="origen" value="Punto público sur, Santiago"')
        self.assertContains(response, "origin=-33.6,-70.7")
        self.assertContains(response, "del punto elegido")
        self.assertContains(response, "en línea recta")
        args["lat"] = "-33.4"
        args["origen"] = "Punto público norte, Santiago"
        response = self.client.get("/medicamentos/", args)
        self.assertEqual(response.context["medicamentos"][0].ofertas[0].sucursal.nombre, "Norte")

    def test_invalid_coordinates_do_not_activate_manual_origin(self):
        response = self.client.get("/medicamentos/", {"lat": "nan", "lon": "-70.7", "origen": "Texto sin ubicación"})
        self.assertEqual(response.context["origen_manual"], "")
        self.assertIsNone(response.context["latitudUsuario"])

    def test_other_branch_page_keeps_route_only_behavior(self):
        response = self.client.get("/farmacias/")
        self.assertNotContains(response, 'id="buscarDireccion"')
        self.assertContains(response, "Punto de partida para Google Maps")
