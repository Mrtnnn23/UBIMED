from django.test import TestCase, override_settings
from django.utils import timezone
from datetime import timedelta
from core.models import Medicamento, Farmacia, Sucursal, OfertaOnline, Disponibilidad


@override_settings(CATALOGO_SIMULADO=False)
class CatalogoOnlineTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pharmacy = Farmacia.objects.create(nombre='Farmacia de prueba')
        cls.real = Medicamento.objects.create(nombre='Producto real de prueba', laboratorio='Laboratorio de prueba', concentracion='500 mg', presentacion='16 comprimidos', principio_activo='Paracetamol')
        cls.demo = Medicamento.objects.create(nombre='Producto simulado', es_demo=True)
        cls.offer = OfertaOnline.objects.create(medicamento=cls.real, farmacia=cls.pharmacy, precio=1234,
            fuente_url='https://salcobrand.cl/products/producto-de-prueba', sku_fuente='PRUEBA-01', consultado=timezone.now(),
            condiciones='Precio normal; stock local no verificado.', imagen_fuente_url='https://static.salcobrand.cl/imagen-de-prueba.jpg')

    def test_real_default_and_demo_separation(self):
        response = self.client.get('/medicamentos/')
        self.assertContains(response, 'Producto real de prueba')
        self.assertNotContains(response, 'Producto simulado')
        response = self.client.get('/medicamentos/?datos=demo')
        self.assertContains(response, 'Producto simulado')
        self.assertNotContains(response, 'Producto real de prueba')

    def test_online_pharmacy_and_ingredient_filters(self):
        response = self.client.get('/medicamentos/', {'farmacia': self.pharmacy.pk, 'q': 'Paracetamol'})
        self.assertEqual(len(response.context['medicamentos']), 1)
        self.assertContains(response, '$1234')
        self.assertContains(response, 'stock en sucursal por confirmar')
        self.assertNotContains(response, 'Fuente de la imagen')
        self.assertNotContains(response, 'Ver precio en farmacia')
        self.assertEqual(OfertaOnline.objects.get(pk=self.offer.pk).fuente_url, self.offer.fuente_url)

    def test_online_offer_routes_to_nearest_registered_branch_of_same_chain(self):
        near = Sucursal.objects.create(farmacia=self.pharmacy, nombre='Cercana', direccion='Dirección de prueba', latitud=-33.51, longitud=-70.76)
        Sucursal.objects.create(farmacia=self.pharmacy, nombre='Lejana', direccion='Dirección de prueba', latitud=-33.6, longitud=-70.8)
        other_chain = Farmacia.objects.create(nombre='Otra farmacia')
        Sucursal.objects.create(farmacia=other_chain, nombre='No corresponde', direccion='Dirección de prueba', latitud=-33.51, longitud=-70.76)
        response = self.client.get('/medicamentos/', {'lat': '-33.51', 'lon': '-70.76', 'orden': 'distancia'})
        offer = response.context['medicamentos'][0].precios_online[0]
        self.assertEqual(offer.sucursal_ruta.pk, near.pk)
        self.assertAlmostEqual(offer.distancia_ruta, 0, places=5)
        self.assertContains(response, 'Cómo llegar')
        self.assertContains(response, 'origin=-33.51,-70.76')
        self.assertContains(response, 'destination=-33.5100000,-70.7600000')
        self.assertEqual(Disponibilidad.objects.count(), 0)

    def test_reference_route_without_location_does_not_claim_to_be_nearest(self):
        branch = Sucursal.objects.create(farmacia=self.pharmacy, nombre='Sucursal de prueba', direccion='Dirección de prueba', latitud=-33.51, longitud=-70.76)
        response = self.client.get('/medicamentos/')
        offer = response.context['medicamentos'][0].precios_online[0]
        self.assertEqual(offer.sucursal_ruta.pk, branch.pk)
        self.assertIsNone(offer.distancia_ruta)
        self.assertContains(response, 'Cómo llegar')
        self.assertNotContains(response, 'km de ti')

    def test_online_price_never_creates_or_claims_branch_stock(self):
        self.assertEqual(Disponibilidad.objects.count(), 0)
        response = self.client.get('/medicamentos/?stock=1')
        self.assertEqual(len(response.context['medicamentos']), 0)

    def test_old_consultation_is_visible(self):
        self.offer.consultado = timezone.now() - timedelta(days=8)
        self.offer.save()
        self.assertContains(self.client.get('/medicamentos/'), 'Consulta antigua')

    def test_real_prices_sort_without_branch_prices(self):
        other = Medicamento.objects.create(nombre='Producto dos')
        OfertaOnline.objects.create(medicamento=other, farmacia=self.pharmacy, precio=2000,
            fuente_url='https://salcobrand.cl/products/producto-dos', sku_fuente='PRUEBA-02', consultado=timezone.now(), condiciones='Prueba')
        ascending = self.client.get('/medicamentos/?orden=precio').context['medicamentos']
        descending = self.client.get('/medicamentos/?orden=precio_desc').context['medicamentos']
        self.assertEqual([med.pk for med in ascending], [self.real.pk, other.pk])
        self.assertEqual([med.pk for med in descending], [other.pk, self.real.pk])
