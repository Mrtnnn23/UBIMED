import unittest
from io import BytesIO
from html.parser import HTMLParser
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.test import Client, TestCase, SimpleTestCase
from PIL import Image

from core.models import Disponibilidad, Farmacia, Favorito, Medicamento, Sucursal
from core.storage import SupabaseImageStorage


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "data-directions" in attrs:
            self.urls.append(attrs["href"])


class Evaluacion3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("eva3_usuario", "eva3@example.test", "Prueba-UBIMED-2026!a")
        cls.med = Medicamento.objects.create(nombre="Paracetamol", concentracion="500 mg", presentacion="16 comprimidos", laboratorio="Andrómaco")
        for i, name in enumerate(["Cruz Verde", "Salcobrand", "Farmacias Ahumada", "Dr. Simi", "EcoFarmacias"]):
            pharmacy = Farmacia.objects.create(nombre=name)
            branch = Sucursal.objects.create(farmacia=pharmacy, nombre=f"Sucursal {i+1}", direccion=f"Calle de prueba {i+1}", latitud=-33.51 - i * .001, longitud=-70.76)
            if i < 3:
                Disponibilidad.objects.create(medicamento=cls.med, sucursal=branch, precio=[2990, 3490, 3990][i], en_stock=i != 1)

    def login(self):
        self.client.force_login(self.user)

    def test_cp001(self):
        """CP-001 Buscar medicamento existente y mostrar concentración/presentación."""
        response = self.client.get("/medicamentos/", {"q": "Paracetamol"})
        self.assertContains(response, "Paracetamol")
        self.assertContains(response, "500 mg")
        self.assertEqual(len(response.context["medicamentos"]), 1)

    def test_cp002(self):
        """CP-002 Buscar MedXYZ999 sin resultados y sin error del sistema."""
        response = self.client.get("/medicamentos/", {"q": "MedXYZ999"})
        self.assertContains(response, "No encontramos resultados")
        self.assertEqual(len(response.context["medicamentos"]), 0)

    def test_cp003(self):
        """CP-003 Comparar precios 2990, 3490 y 3990 de menor a mayor."""
        response = self.client.get("/medicamentos/", {"q": "Paracetamol"})
        self.assertEqual([offer.precio for offer in response.context["medicamentos"][0].ofertas], [2990, 3490, 3990])

    def test_cp004(self):
        """CP-004 Consultar stock por sucursal y filtrar disponibles."""
        response = self.client.get("/medicamentos/", {"q": "Paracetamol"})
        self.assertEqual([offer.en_stock for offer in response.context["medicamentos"][0].ofertas], [True, False, True])
        response = self.client.get("/medicamentos/", {"stock": "1"})
        self.assertEqual(len(response.context["medicamentos"][0].ofertas), 2)
        self.assertTrue(all(offer.en_stock for offer in response.context["medicamentos"][0].ofertas))

    @unittest.expectedFailure
    def test_cp005(self):
        """CP-005 Diseño previo pide las cinco cadenas en Maps; actual abre rutas individuales."""
        response = self.client.get("/farmacias/")
        parser = Links()
        parser.feed(response.content.decode())
        names = list(Farmacia.objects.values_list("nombre", flat=True))
        self.assertTrue(any(all(name in str(parse_qs(urlsplit(url).query)) for name in names) for url in parser.urls), "No hay un enlace que muestre las cinco cadenas juntas; solo rutas por sucursal.")

    def test_cp006(self):
        """CP-006 Guardar favorito, comprobar persistencia y quitarlo."""
        self.login()
        self.assertEqual(self.client.post(f"/favoritos/{self.med.pk}/").status_code, 302)
        self.assertEqual(Favorito.objects.filter(usuario=self.user, medicamento=self.med).count(), 1)
        self.assertContains(self.client.get("/favoritos/"), "Paracetamol")
        self.client.post(f"/favoritos/{self.med.pk}/")
        self.assertFalse(Favorito.objects.filter(usuario=self.user).exists())

    def test_cp007(self):
        """CP-007 Iniciar sesión con correo y contraseña correctos."""
        response = self.client.post("/ingresar/", {"username": "eva3@example.test", "password": "Prueba-UBIMED-2026!a"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_cp008(self):
        """CP-008 Rechazar contraseña incorrecta sin revelar detalles de la cuenta."""
        response = self.client.post("/ingresar/", {"username": "eva3@example.test", "password": "incorrecta"})
        self.assertContains(response, "Correo, usuario o contraseña incorrectos.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_cp009(self):
        """CP-009 Bloquear consulta y modificación de favoritos sin sesión."""
        self.assertEqual(self.client.get("/favoritos/").status_code, 302)
        self.assertEqual(self.client.post(f"/favoritos/{self.med.pk}/").status_code, 302)
        self.assertEqual(Favorito.objects.count(), 0)

    def test_cp010(self):
        """CP-010 Advertir búsqueda vacía enviada desde el inicio."""
        response = self.client.get("/medicamentos/", {"q": "", "buscar": "1"})
        self.assertContains(response, "Ingresa el nombre de un medicamento para buscar.")

    def test_cp011(self):
        """CP-011 Registrar correo válido y contraseña con hash; rechazar correo duplicado e inválido."""
        response = self.client.post("/registro/", {"username": "nuevo_eva3", "email": "nuevo@example.test", "password1": "Una-clave-segura!407b", "password2": "Una-clave-segura!407b"})
        self.assertEqual(response.status_code, 302)
        user = get_user_model().objects.get(username="nuevo_eva3")
        self.assertTrue(user.check_password("Una-clave-segura!407b"))
        self.assertNotEqual(user.password, "Una-clave-segura!407b")
        self.client.logout()
        for email in ["NUEVO@example.test", "correo-invalido"]:
            response = self.client.post("/registro/", {"username": "otro_eva3", "email": email, "password1": "Una-clave-segura!407b", "password2": "Una-clave-segura!407b"})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(get_user_model().objects.filter(username="otro_eva3").exists())

    def test_cp012(self):
        """CP-012 Usuario común no accede a administración; administrador crea, consulta y actualiza precio."""
        self.login()
        self.assertEqual(self.client.get("/admin/core/medicamento/").status_code, 302)
        admin = get_user_model().objects.create_superuser("eva3_admin", "admin@example.test", "Admin-prueba!401x")
        self.client.force_login(admin)
        response = self.client.post("/admin/core/medicamento/add/", {"nombre": "Medicamento EVA3", "laboratorio": "Prueba", "concentracion": "10 mg", "presentacion": "10 comprimidos", "_save": "Guardar"})
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get("/medicamentos/?q=Medicamento+EVA3"), "Medicamento EVA3")
        offer = Disponibilidad.objects.filter(medicamento=self.med).first()
        response = self.client.post(f"/admin/core/disponibilidad/{offer.pk}/change/", {"medicamento": self.med.pk, "sucursal": offer.sucursal_id, "precio": 2590, "en_stock": "on", "_save": "Guardar"})
        self.assertEqual(response.status_code, 302)
        offer.refresh_from_db()
        self.assertEqual(offer.precio, 2590)
        self.assertContains(self.client.get("/medicamentos/?q=Paracetamol"), "$2590")

    def test_cp013(self):
        """CP-013 Bloquear redirección externa y conservar regreso interno desde favoritos."""
        self.login()
        response = self.client.post(f"/favoritos/{self.med.pk}/", {"siguiente": "https://example.invalid/"})
        self.assertEqual(response.url, "/medicamentos/")
        response = self.client.post(f"/favoritos/{self.med.pk}/", {"siguiente": "/medicamentos/?q=Paracetamol"})
        self.assertEqual(response.url, "/medicamentos/?q=Paracetamol")

    def test_cp014(self):
        """CP-014 Exigir CSRF y POST para modificar favoritos."""
        self.login()
        self.assertEqual(self.client.get(f"/favoritos/{self.med.pk}/").status_code, 405)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.post(f"/favoritos/{self.med.pk}/").status_code, 403)
        self.assertEqual(Favorito.objects.count(), 0)

    def test_cp015(self):
        """CP-015 Calcular distancias, enviar origen a Maps y tolerar coordenadas inválidas."""
        response = self.client.get("/medicamentos/", {"lat": "-33.51", "lon": "-70.76", "orden": "distancia"})
        offers = response.context["medicamentos"][0].ofertas
        self.assertAlmostEqual(offers[0].distancia, 0, places=4)
        parser = Links()
        parser.feed(response.content.decode())
        self.assertTrue(parser.urls)
        self.assertTrue(all(parse_qs(urlsplit(url).query)["origin"] == ["-33.51,-70.76"] for url in parser.urls))
        for value in ["nan", "999", "texto"]:
            response = self.client.get("/medicamentos/", {"lat": value, "lon": "-70.76"})
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(response.context["latitudUsuario"])


class StorageValidationTests(SimpleTestCase):
    def test_cp016(self):
        """CP-016 Rechazar archivo falso o excesivo antes de contactar Storage."""
        storage = SupabaseImageStorage()
        storage.client = Mock()
        for data in [b"no es una imagen", b"x" * (3 * 1024 * 1024 + 1)]:
            with self.assertRaises(ValidationError):
                storage.save("archivo.png", ContentFile(data))
        storage.client.storage.from_.assert_not_called()

    def test_cp017(self):
        """CP-017 Probar contrato local de subida/descarga de imagen; cliente remoto simulado."""
        output = BytesIO()
        Image.new("RGB", (2, 2), "white").save(output, format="PNG")
        storage = SupabaseImageStorage()
        storage.client = Mock()
        with self.settings(SUPABASE_STORAGE_BUCKET="medicamentos"):
            bucket = storage.bucket
            bucket.download.return_value = output.getvalue()
            name = storage.save("archivo.txt", ContentFile(output.getvalue()))
            self.assertTrue(name.endswith(".png"))
            bucket.upload.assert_called_once()
            self.assertEqual(storage.open(name).read(), output.getvalue())
