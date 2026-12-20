import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Outfit, Prenda

MEDIA_TMP = tempfile.mkdtemp(prefix='probador_test_')


def imagen(nombre='f.png', color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new('RGB', (30, 40), color).save(buf, 'PNG')
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type='image/png')


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class ProbadorTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def subir(self, nombre='Camisa blanca lisa', categoria='camisa', **extra):
        return self.client.post(
            reverse('probador:agregar'),
            {'nombre': nombre, 'categoria': categoria, 'imagen': imagen(), **extra},
        )

    def test_index_incluye_catalogo(self):
        Prenda.objects.create(slug='playera_negra', nombre='Playera negra', categoria='playera', imagen='prendas/playeras/playera_negra.jpg')
        r = self.client.get(reverse('probador:index'))
        self.assertEqual(r.status_code, 200)
        catalogo = r.context['catalogo']
        self.assertEqual(len(catalogo['cats']), 7)
        self.assertEqual(catalogo['items'][0]['id'], 'playera_negra')
        self.assertTrue(next(c for c in catalogo['cats'] if c['id'] == 'calzado')['single'])
        self.assertContains(r, 'id="catalogo"')

    def test_pagina_agregar(self):
        self.assertEqual(self.client.get(reverse('probador:agregar')).status_code, 200)

    def test_agregar_crea_prenda_en_carpeta_de_categoria(self):
        r = self.subir()
        self.assertEqual(r.status_code, 200)
        p = Prenda.objects.get(slug='camisa_blanca_lisa')
        self.assertEqual(p.imagen.name, 'prendas/camisas/camisa_blanca_lisa.png')
        self.assertTrue(p.imagen.storage.exists(p.imagen.name))

    def test_nombre_duplicado_pide_confirmacion_y_se_puede_reemplazar(self):
        self.subir()
        r = self.subir()
        self.assertEqual(r.status_code, 409)
        self.assertTrue(r.json()['existe'])
        r = self.subir(categoria='playera', reemplazar='1')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Prenda.objects.count(), 1)
        self.assertEqual(Prenda.objects.get().imagen.name, 'prendas/playeras/camisa_blanca_lisa.png')

    def test_rechaza_archivo_que_no_es_imagen(self):
        falso = SimpleUploadedFile('x.png', b'no soy una imagen', content_type='image/png')
        r = self.client.post(reverse('probador:agregar'), {'nombre': 'Algo', 'categoria': 'camisa', 'imagen': falso})
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Prenda.objects.exists())

    def test_rechaza_nombre_sin_letras_ni_numeros(self):
        r = self.subir(nombre='***')
        self.assertEqual(r.status_code, 400)

    def test_rechaza_categoria_invalida(self):
        r = self.subir(categoria='sombrero')
        self.assertEqual(r.status_code, 400)

    def guardar(self, **extra):
        return self.client.post(reverse('probador:guardar_outfit'), {'imagen': imagen('outfit.jpg'), **extra})

    def test_guardar_outfit_en_media_con_sus_prendas(self):
        Prenda.objects.create(slug='playera_negra', nombre='Playera negra', categoria='playera', imagen='prendas/playeras/playera_negra.jpg')
        r = self.guardar(prendas=['playera_negra', 'no_existe'])
        self.assertEqual(r.status_code, 200)
        o = Outfit.objects.get()
        self.assertTrue(o.imagen.name.startswith('outfits/'))
        self.assertTrue(o.imagen.storage.exists(o.imagen.name))
        self.assertEqual([p.slug for p in o.prendas.all()], ['playera_negra'])

    def test_guardar_outfit_rechaza_archivo_invalido(self):
        falso = SimpleUploadedFile('x.jpg', b'no soy una imagen', content_type='image/jpeg')
        r = self.client.post(reverse('probador:guardar_outfit'), {'imagen': falso})
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Outfit.objects.exists())

    def test_guardar_outfit_solo_acepta_post(self):
        self.assertEqual(self.client.get(reverse('probador:guardar_outfit')).status_code, 405)

    def test_galeria_vacia_y_con_outfits(self):
        r = self.client.get(reverse('probador:outfits'))
        self.assertContains(r, 'Todavía no has guardado outfits')
        self.guardar()
        r = self.client.get(reverse('probador:outfits'))
        self.assertContains(r, Outfit.objects.get().imagen.url)
