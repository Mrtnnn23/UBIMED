from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from core.forms import RegistroForm


class RegistroDuplicadoTests(TestCase):
    def payload(self, name='Martín'):
        return {'username': name, 'email': 'registro-prueba@example.test',
                'password1': 'Clave-de-Pruebas!749q', 'password2': 'Clave-de-Pruebas!749q'}

    def test_existing_username_returns_form_error_without_changing_account(self):
        user = get_user_model().objects.create_user(username='Martín', email='existente@example.test', password='Clave-original!462q')
        original_hash = user.password
        for name in ['Martín', 'martín']:
            response = self.client.post('/registro/', self.payload(name))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Este nombre de usuario ya está registrado')
            self.assertNotContains(response, 'IntegrityError')
            self.assertNotIn('_auth_user_id', self.client.session)
        user.refresh_from_db()
        self.assertEqual(user.password, original_hash)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_name_claimed_after_validation_returns_error_and_connection_stays_usable(self):
        original_validation = RegistroForm.is_valid

        def concurrent_registration(form):
            valid = original_validation(form)
            self.assertTrue(valid)
            # Simulate a second request completing between validation and INSERT.
            get_user_model().objects.create_user(username='Martín', email='otra-cuenta@example.test', password='Clave-original!462q')
            return valid

        with patch('core.views.RegistroForm.is_valid', new=concurrent_registration):
            response = self.client.post('/registro/', self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Este nombre de usuario ya está registrado')
        self.assertNotContains(response, 'IntegrityError')
        self.assertEqual(get_user_model().objects.count(), 1)
        self.assertTrue(get_user_model().objects.get(username='Martín').check_password('Clave-original!462q'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_repeated_registration_does_not_create_second_account(self):
        response = self.client.post('/registro/', self.payload())
        self.assertEqual(response.status_code, 302)
        self.assertIn('_auth_user_id', self.client.session)
        self.client.logout()
        response = self.client.post('/registro/', self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Este nombre de usuario ya está registrado')
        self.assertEqual(get_user_model().objects.count(), 1)
