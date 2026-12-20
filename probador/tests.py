import io
import os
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

    def tearDown(self):
        # Cada prueba parte de una carpeta de media vacía.
        for hijo in os.listdir(MEDIA_TMP):
            shutil.rmtree(os.path.join(MEDIA_TMP, hijo), ignore_errors=True)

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
        self.assertRegex(o.imagen.name, r'^outfits/outfit_[0-9a-f]{8}\.jpg$')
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

    def test_guardar_outfit_con_ocasion_y_clima(self):
        r = self.guardar(ocasion='citas', clima='frio')
        self.assertEqual(r.status_code, 200)
        o = Outfit.objects.get()
        self.assertEqual((o.ocasion, o.clima), ('citas', 'frio'))

    def test_guardar_outfit_rechaza_ocasion_o_clima_invalidos(self):
        self.assertEqual(self.guardar(ocasion='fiesta').status_code, 400)
        self.assertEqual(self.guardar(clima='nieve').status_code, 400)
        self.assertFalse(Outfit.objects.exists())

    def test_galeria_filtra_por_ocasion_y_clima(self):
        self.guardar(ocasion='citas', clima='frio')
        self.guardar(ocasion='citas', clima='calor')
        self.guardar(ocasion='trabajo', clima='frio')
        url = reverse('probador:outfits')
        self.assertEqual(len(self.client.get(url).context['outfits']), 3)
        self.assertEqual(len(self.client.get(url, {'ocasion': 'citas'}).context['outfits']), 2)
        self.assertEqual(len(self.client.get(url, {'clima': 'frio'}).context['outfits']), 2)
        self.assertEqual(len(self.client.get(url, {'ocasion': 'citas', 'clima': 'frio'}).context['outfits']), 1)
        # Un valor desconocido se ignora en lugar de vaciar la galería.
        self.assertEqual(len(self.client.get(url, {'ocasion': 'fiesta'}).context['outfits']), 3)

    def test_eliminar_outfit_borra_registro_y_archivo(self):
        self.guardar()
        o = Outfit.objects.get()
        nombre, storage = o.imagen.name, o.imagen.storage
        self.assertTrue(storage.exists(nombre))
        r = self.client.post(reverse('probador:eliminar_outfit', args=[o.pk]), {'ocasion': 'citas', 'clima': ''})
        self.assertRedirects(r, reverse('probador:outfits') + '?ocasion=citas')
        self.assertFalse(Outfit.objects.exists())
        self.assertFalse(storage.exists(nombre))

    def test_eliminar_outfit_solo_post_y_404_si_no_existe(self):
        self.guardar()
        o = Outfit.objects.get()
        self.assertEqual(self.client.get(reverse('probador:eliminar_outfit', args=[o.pk])).status_code, 405)
        self.assertTrue(Outfit.objects.exists())
        self.assertEqual(self.client.post(reverse('probador:eliminar_outfit', args=[9999])).status_code, 404)

    def test_pantalla_de_prendas_lista_por_categoria(self):
        self.subir()
        r = self.client.get(reverse('probador:prendas'))
        self.assertContains(r, 'Camisa blanca lisa')
        self.assertContains(r, reverse('probador:editar_prenda', args=['camisa_blanca_lisa']))
        self.assertEqual(self.client.get(reverse('probador:prendas')).context['total'], 1)

    def test_pantalla_de_prendas_vacia(self):
        self.assertContains(self.client.get(reverse('probador:prendas')), 'Todavía no tienes prendas')

    def test_pagina_editar_prenda_carga_el_editor(self):
        self.subir()
        r = self.client.get(reverse('probador:editar_prenda', args=['camisa_blanca_lisa']))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Guardar cambios')
        self.assertContains(r, 'id="editar"')
        self.assertEqual(self.client.get(reverse('probador:editar_prenda', args=['nada'])).status_code, 404)

    def test_editar_prenda_reemplaza_la_foto_sin_cambiar_nombre_ni_categoria(self):
        self.subir()
        p = Prenda.objects.get()
        antes = p.modificada
        r = self.client.post(
            reverse('probador:editar_prenda', args=[p.slug]),
            {'imagen': imagen('nueva.jpg', (10, 200, 10))},
        )
        self.assertEqual(r.status_code, 200)
        p.refresh_from_db()
        self.assertEqual((p.slug, p.nombre, p.categoria), ('camisa_blanca_lisa', 'Camisa blanca lisa', 'camisa'))
        self.assertEqual(p.imagen.name, 'prendas/camisas/camisa_blanca_lisa.jpg')
        self.assertTrue(p.imagen.storage.exists(p.imagen.name))
        self.assertFalse(p.imagen.storage.exists('prendas/camisas/camisa_blanca_lisa.png'))
        self.assertGreater(p.modificada, antes)
        self.assertIn('?v=', r.json()['url'])

    def test_editar_prenda_rechaza_archivo_invalido(self):
        self.subir()
        p = Prenda.objects.get()
        falso = SimpleUploadedFile('x.png', b'no soy una imagen', content_type='image/png')
        r = self.client.post(reverse('probador:editar_prenda', args=[p.slug]), {'imagen': falso})
        self.assertEqual(r.status_code, 400)
        p.refresh_from_db()
        self.assertTrue(p.imagen.storage.exists(p.imagen.name))

    def test_eliminar_prenda_borra_registro_y_archivo(self):
        self.subir()
        p = Prenda.objects.get()
        nombre, storage = p.imagen.name, p.imagen.storage
        r = self.client.post(reverse('probador:eliminar_prenda', args=[p.slug]))
        self.assertRedirects(r, reverse('probador:prendas'))
        self.assertFalse(Prenda.objects.exists())
        self.assertFalse(storage.exists(nombre))

    def test_eliminar_prenda_no_borra_los_outfits_que_la_usan(self):
        self.subir()
        self.guardar(prendas=['camisa_blanca_lisa'])
        self.client.post(reverse('probador:eliminar_prenda', args=['camisa_blanca_lisa']))
        self.assertEqual(Outfit.objects.count(), 1)

    def test_eliminar_prenda_solo_post(self):
        self.subir()
        self.assertEqual(self.client.get(reverse('probador:eliminar_prenda', args=['camisa_blanca_lisa'])).status_code, 405)
        self.assertTrue(Prenda.objects.exists())

    def test_editar_prenda_deja_aviso_en_mis_prendas(self):
        self.subir()
        self.client.post(reverse('probador:editar_prenda', args=['camisa_blanca_lisa']), {'imagen': imagen('n.jpg')})
        r = self.client.get(reverse('probador:prendas'))
        self.assertContains(r, 'Se guardaron los cambios de «Camisa blanca lisa».')
        # El aviso se muestra una sola vez.
        self.assertNotContains(self.client.get(reverse('probador:prendas')), 'Se guardaron los cambios')

    def test_pagina_editar_incluye_url_de_regreso(self):
        self.subir()
        r = self.client.get(reverse('probador:editar_prenda', args=['camisa_blanca_lisa']))
        self.assertContains(r, reverse('probador:prendas'))

    def test_menu_en_todas_las_pantallas_con_la_activa_marcada(self):
        self.subir()
        casos = [
            (reverse('probador:index'), 'index'),
            (reverse('probador:prendas'), 'prendas'),
            (reverse('probador:editar_prenda', args=['camisa_blanca_lisa']), 'prendas'),
            (reverse('probador:outfits'), 'outfits'),
            (reverse('probador:agregar'), 'agregar'),
        ]
        for url, activa in casos:
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertContains(r, 'id="menuNav"')
                for destino in ('index', 'prendas', 'outfits', 'agregar'):
                    self.assertContains(r, f'href="{reverse("probador:" + destino)}"')
                # Solo una entrada del menú queda marcada como página actual.
                self.assertContains(r, 'aria-current="page"', count=1)
                self.assertContains(r, f'href="{reverse("probador:" + activa)}" class="on"')

    def test_css_y_js_llevan_version_para_evitar_cache_viejo(self):
        r = self.client.get(reverse('probador:index'))
        self.assertRegex(r.content.decode(), r'js/probador/render\.js\?v=\d+')
        self.assertRegex(r.content.decode(), r'css/main\.css\?v=\d+')