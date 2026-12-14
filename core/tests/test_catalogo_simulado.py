from django.test import TestCase, override_settings
from django.utils import timezone
from core.models import Medicamento, Farmacia, Sucursal, Disponibilidad, OfertaOnline


@override_settings(CATALOGO_SIMULADO=True)
class CatalogoSimuladoTests(TestCase):
    def setUp(self):
        self.med = Medicamento.objects.create(nombre='Producto con imagen', imagen='medicamentos/prueba.jpg')
        self.chain = Farmacia.objects.create(nombre='Cadena de prueba')
        self.near = Sucursal.objects.create(farmacia=self.chain, nombre='Cercana', direccion='Prueba', latitud=-33.5, longitud=-70.7)
        far = Sucursal.objects.create(farmacia=self.chain, nombre='Lejana', direccion='Prueba', latitud=-34.5, longitud=-70.7)
        Disponibilidad.objects.create(medicamento=self.med, sucursal=self.near, precio=2000, en_stock=True)
        Disponibilidad.objects.create(medicamento=self.med, sucursal=far, precio=1000, en_stock=True)
        OfertaOnline.objects.create(medicamento=self.med, farmacia=self.chain, precio=99999, consultado=timezone.now(), fuente_url='https://example.com/precio')

    def test_simulation_hides_web_history_but_keeps_image_and_route(self):
        response = self.client.get('/medicamentos/', {'datos': 'real'})
        self.assertContains(response, 'Precios y stock simulados')
        self.assertContains(response, self.med.imagen.url)
        self.assertContains(response, 'Cómo llegar')
        self.assertNotContains(response, 'Consultado:')
        self.assertNotContains(response, 'stock en sucursal por confirmar')
        self.assertNotContains(response, '$99999')
        offers = response.context['medicamentos'][0].ofertas
        self.assertEqual([o.precio for o in offers], [2000, 2000])
        self.assertEqual(OfertaOnline.objects.count(), 1)

    def test_nearest_branches_can_repeat_chain_ahead_of_another_chain(self):
        chain = Farmacia.objects.create(nombre='Otra cadena')
        farther = Sucursal.objects.create(farmacia=chain, nombre='Más lejana', direccion='Prueba', latitud=-35.5, longitud=-70.7)
        Disponibilidad.objects.create(medicamento=self.med, sucursal=farther, precio=500, en_stock=True)
        response = self.client.get('/medicamentos/', {'lat': '-33.5', 'lon': '-70.7', 'orden': 'distancia', 'stock': '1'})
        offers = response.context['medicamentos'][0].ofertas
        self.assertEqual([o.sucursal.farmacia_id for o in offers], [self.chain.pk, self.chain.pk, chain.pk])
        self.assertEqual(offers[0].sucursal_id, self.near.pk)
        self.assertEqual([o.distancia for o in offers], sorted(o.distancia for o in offers))
        self.assertContains(response, 'origin=-33.5,-70.7')
        Disponibilidad.objects.filter(sucursal=self.near).update(en_stock=False)
        response = self.client.get('/medicamentos/', {'lat': '-33.5', 'lon': '-70.7', 'orden': 'distancia', 'stock': '1'})
        self.assertNotEqual(response.context['medicamentos'][0].ofertas[0].sucursal_id, self.near.pk)

    def test_distance_order_and_stock_filter_are_independent(self):
        Disponibilidad.objects.filter(sucursal=self.near).update(en_stock=False)
        response = self.client.get('/medicamentos/', {'lat': '-33.5', 'lon': '-70.7', 'orden': 'distancia'})
        offers = response.context['medicamentos'][0].ofertas
        self.assertEqual(offers[0].sucursal_id, self.near.pk)
        self.assertFalse(offers[0].en_stock)

    def test_three_visible_branches_and_expansion_per_medicine(self):
        from html.parser import HTMLParser

        class OffersParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.visibility = []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == 'div' and attrs.get('class') == 'offer':
                    self.visibility.append('hidden' not in attrs)

        for index in range(3):
            branch = Sucursal.objects.create(farmacia=self.chain, nombre=f'Otra {index}', direccion='Prueba')
            Disponibilidad.objects.create(medicamento=self.med, sucursal=branch, precio=3000 + index, en_stock=True)
        response = self.client.get('/medicamentos/')
        parser = OffersParser()
        parser.feed(response.content.decode())
        self.assertEqual(parser.visibility, [True, True, True, False, False])
        self.assertContains(response, 'Mostrar más sucursales (2)')
        self.assertContains(response, f'aria-controls="ofertas-{self.med.pk}"')
        self.assertContains(response, 'aria-expanded="false"')

    def test_few_branches_need_no_expansion(self):
        response = self.client.get('/medicamentos/')
        self.assertNotContains(response, 'data-toggle-offers')
