from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from core.models import Medicamento


@override_settings(STORAGES={
    'default': {'BACKEND': 'django.core.files.storage.InMemoryStorage'},
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
})
class ImagenMedicamentoTests(SimpleTestCase):
    def test_usa_la_imagen_del_storage(self):
        medicamento = Medicamento(imagen='medicamentos/prueba.jpg')
        self.assertEqual(medicamento.url_imagen, medicamento.imagen.url)

    def test_sin_imagen_devuelve_vacio(self):
        self.assertEqual(Medicamento().url_imagen, '')

    def test_fallo_del_storage_no_rompe_el_catalogo(self):
        medicamento = Medicamento(imagen='medicamentos/prueba.jpg')
        with patch.object(medicamento.imagen.storage, 'url', side_effect=RuntimeError):
            with self.assertLogs('core.models', level='WARNING'):
                self.assertEqual(medicamento.url_imagen, '')
