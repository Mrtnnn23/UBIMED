from django.test import TestCase, override_settings
from core.models import Medicamento


@override_settings(CATALOGO_SIMULADO=True)
class PrincipioActivoTests(TestCase):
    def test_brand_and_ingredient_find_same_product_with_clear_title(self):
        med = Medicamento.objects.create(nombre='Alexia', principio_activo='Fexofenadina')
        for query in ['Alexia', 'fexofenadina']:
            response = self.client.get('/medicamentos/', {'q': query})
            self.assertEqual([m.pk for m in response.context['medicamentos']], [med.pk])
            self.assertContains(response, '<h3>Alexia (Fexofenadina)</h3>', html=True)

    def test_generic_name_is_not_duplicated_or_left_with_empty_parentheses(self):
        for name, ingredient in [('Paracetamol', ' paracetamol '), ('Losartán', 'Losartan'), ('Producto', '')]:
            med = Medicamento(nombre=name, principio_activo=ingredient)
            self.assertEqual(med.nombre_con_principio_activo, name)
