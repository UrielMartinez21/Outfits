import io
import os
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Clima, Ocasion, Outfit, Prenda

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
        self.assertEqual((o.ocasion.slug, o.clima.slug), ('citas', 'frio'))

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
            (reverse('probador:inicio'), 'inicio'),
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
                for destino in ('inicio', 'index', 'prendas', 'outfits', 'agregar', 'etiquetas'):
                    self.assertContains(r, f'href="{reverse("probador:" + destino)}"')
                # Solo una entrada del menú queda marcada como página actual.
                self.assertContains(r, 'aria-current="page"', count=1)
                self.assertContains(r, f'href="{reverse("probador:" + activa)}" class="on"')

    def test_css_y_js_llevan_version_para_evitar_cache_viejo(self):
        r = self.client.get(reverse('probador:index'))
        self.assertRegex(r.content.decode(), r'js/probador/render\.js\?v=\d+')
        self.assertRegex(r.content.decode(), r'css/main\.css\?v=\d+')

    # ---------- Ocasiones y climas ----------
    def test_ocasiones_y_climas_iniciales(self):
        self.assertEqual(sorted(Ocasion.objects.values_list('slug', flat=True)), ['amigos', 'citas', 'trabajo'])
        self.assertEqual(sorted(Clima.objects.values_list('slug', flat=True)), ['calor', 'frio', 'templado'])

    def test_pantalla_etiquetas_muestra_ambas_listas_y_usos(self):
        self.guardar(ocasion='citas', clima='frio')
        r = self.client.get(reverse('probador:etiquetas'))
        self.assertContains(r, 'Ocasiones')
        self.assertContains(r, 'Climas')
        self.assertContains(r, 'Frío')
        citas = next(e for s in r.context['secciones'] if s['tipo'] == 'ocasion' for e in s['items'] if e.slug == 'citas')
        self.assertEqual(citas.usos, 1)

    def test_crear_ocasion_y_usarla_al_guardar_y_filtrar(self):
        r = self.client.post(reverse('probador:crear_etiqueta', args=['ocasion']), {'nombre': '  Boda   de día '})
        self.assertRedirects(r, reverse('probador:etiquetas'))
        boda = Ocasion.objects.get(slug='boda-de-dia')
        self.assertEqual(boda.nombre, 'Boda de día')
        # Aparece en el modal del probador y sirve para guardar y filtrar.
        self.assertContains(self.client.get(reverse('probador:index')), 'value="boda-de-dia"')
        self.assertEqual(self.guardar(ocasion='boda-de-dia').status_code, 200)
        self.guardar(ocasion='citas')
        r = self.client.get(reverse('probador:outfits'), {'ocasion': 'boda-de-dia'})
        self.assertEqual(len(r.context['outfits']), 1)
        self.assertContains(r, 'Boda de día')

    def test_crear_clima(self):
        self.client.post(reverse('probador:crear_etiqueta', args=['clima']), {'nombre': 'Lluvia'})
        self.assertTrue(Clima.objects.filter(slug='lluvia', nombre='Lluvia').exists())

    def test_crear_rechaza_duplicados_y_nombres_vacios(self):
        url = reverse('probador:crear_etiqueta', args=['clima'])
        for nombre in ('frío', 'Frio', '***', ''):
            with self.subTest(nombre=nombre):
                self.client.post(url, {'nombre': nombre})
        self.assertEqual(Clima.objects.count(), 3)
        r = self.client.post(url, {'nombre': 'frío'}, follow=True)
        self.assertContains(r, 'Ya existe')

    def test_renombrar_conserva_slug_y_outfits(self):
        self.guardar(ocasion='citas')
        citas = Ocasion.objects.get(slug='citas')
        r = self.client.post(reverse('probador:editar_etiqueta', args=['ocasion', citas.pk]), {'nombre': 'Cita romántica'}, follow=True)
        self.assertContains(r, '«Citas» ahora se llama «Cita romántica»')
        citas.refresh_from_db()
        self.assertEqual((citas.slug, citas.nombre), ('citas', 'Cita romántica'))
        self.assertEqual(Outfit.objects.get().ocasion, citas)

    def test_renombrar_rechaza_nombre_de_otra(self):
        citas = Ocasion.objects.get(slug='citas')
        self.client.post(reverse('probador:editar_etiqueta', args=['ocasion', citas.pk]), {'nombre': 'amigos'})
        citas.refresh_from_db()
        self.assertEqual(citas.nombre, 'Citas')

    def test_eliminar_deja_outfits_sin_especificar(self):
        self.guardar(ocasion='citas', clima='frio')
        frio = Clima.objects.get(slug='frio')
        r = self.client.post(reverse('probador:eliminar_etiqueta', args=['clima', frio.pk]))
        self.assertRedirects(r, reverse('probador:etiquetas'))
        self.assertFalse(Clima.objects.filter(slug='frio').exists())
        o = Outfit.objects.get()
        self.assertIsNone(o.clima)
        self.assertEqual(o.ocasion.slug, 'citas')

    def test_etiquetas_tipo_invalido_y_solo_post(self):
        self.assertEqual(self.client.post(reverse('probador:crear_etiqueta', args=['color']), {'nombre': 'Rojo'}).status_code, 404)
        citas = Ocasion.objects.get(slug='citas')
        self.assertEqual(self.client.get(reverse('probador:eliminar_etiqueta', args=['ocasion', citas.pk])).status_code, 405)
        self.assertTrue(Ocasion.objects.filter(pk=citas.pk).exists())

    def test_inicio_muestra_tarjetas_de_cada_seccion(self):
        self.subir()
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, 'probador/inicio.html')
        for nombre in ('index', 'prendas', 'outfits', 'etiquetas', 'agregar'):
            self.assertContains(r, f'class="tarjeta" href="{reverse("probador:" + nombre)}"')
        self.assertContains(r, '1 prenda<')
        self.assertContains(r, '0 outfits')

    def test_probador_vive_en_su_propia_url(self):
        self.assertEqual(reverse('probador:index'), '/probador/')
        self.assertTemplateUsed(self.client.get('/probador/'), 'probador/index.html')

    # ---------- Editar outfits ----------
    def _outfit_con_prenda(self):
        self.subir()
        self.guardar(prendas=['camisa_blanca_lisa'], ocasion='citas', clima='frio')
        return Outfit.objects.get()

    def test_galeria_tiene_boton_editar(self):
        o = self._outfit_con_prenda()
        self.assertContains(self.client.get(reverse('probador:outfits')), reverse('probador:editar_outfit', args=[o.pk]))

    def test_pagina_editar_outfit_precarga_prendas_y_etiquetas(self):
        o = self._outfit_con_prenda()
        r = self.client.get(reverse('probador:editar_outfit', args=[o.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Guardar como nuevo')
        editar = r.context['catalogo']['editar']
        self.assertEqual(editar['prendas'], ['camisa_blanca_lisa'])
        self.assertEqual((editar['ocasion'], editar['clima']), ('citas', 'frio'))
        self.assertEqual(editar['url'], reverse('probador:editar_outfit', args=[o.pk]))
        self.assertEqual(self.client.get(reverse('probador:editar_outfit', args=[9999])).status_code, 404)

    def test_probador_normal_no_esta_en_modo_edicion(self):
        r = self.client.get(reverse('probador:index'))
        self.assertNotIn('editar', r.context['catalogo'])
        self.assertNotContains(r, 'Guardar como nuevo')

    def test_editar_outfit_reemplaza_imagen_etiquetas_y_prendas(self):
        o = self._outfit_con_prenda()
        self.subir(nombre='Playera negra', categoria='playera')
        storage, anterior = o.imagen.storage, o.imagen.name
        r = self.client.post(reverse('probador:editar_outfit', args=[o.pk]), {
            'imagen': imagen('outfit.jpg', (0, 0, 200)), 'ocasion': 'trabajo', 'clima': '', 'prendas': ['playera_negra'],
        })
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Outfit.objects.count(), 1)
        o.refresh_from_db()
        self.assertEqual(o.ocasion.slug, 'trabajo')
        self.assertIsNone(o.clima)
        self.assertEqual([p.slug for p in o.prendas.all()], ['playera_negra'])
        self.assertNotEqual(o.imagen.name, anterior)
        self.assertTrue(storage.exists(o.imagen.name))
        self.assertFalse(storage.exists(anterior))
        self.assertContains(self.client.get(reverse('probador:outfits')), 'Se guardaron los cambios del outfit.')

    def test_editar_outfit_invalido_no_cambia_nada(self):
        o = self._outfit_con_prenda()
        anterior = o.imagen.name
        falso = SimpleUploadedFile('x.jpg', b'no soy una imagen', content_type='image/jpeg')
        r = self.client.post(reverse('probador:editar_outfit', args=[o.pk]), {'imagen': falso, 'ocasion': 'trabajo'})
        self.assertEqual(r.status_code, 400)
        o.refresh_from_db()
        self.assertEqual((o.imagen.name, o.ocasion.slug), (anterior, 'citas'))
        self.assertTrue(o.imagen.storage.exists(anterior))

    def test_guardar_como_nuevo_desde_edicion_conserva_el_original(self):
        o = self._outfit_con_prenda()
        self.guardar(prendas=['camisa_blanca_lisa'], ocasion='amigos', desde_edicion='1')
        self.assertEqual(Outfit.objects.count(), 2)
        o.refresh_from_db()
        self.assertEqual(o.ocasion.slug, 'citas')
        self.assertContains(self.client.get(reverse('probador:outfits')), 'el original no cambió')

    def test_menu_marca_mis_outfits_al_editar(self):
        o = self._outfit_con_prenda()
        r = self.client.get(reverse('probador:editar_outfit', args=[o.pk]))
        self.assertContains(r, f'href="{reverse("probador:outfits")}" class="on"')

    # ---------- Interacción ----------
    def test_todas_las_pantallas_cargan_comun_js(self):
        for url in ('/', reverse('probador:index'), reverse('probador:prendas'), reverse('probador:outfits'), reverse('probador:agregar')):
            with self.subTest(url=url):
                self.assertRegex(self.client.get(url).content.decode(), r'js/probador/comun\.js\?v=\d+')

    def test_probador_tiene_buscador(self):
        r = self.client.get(reverse('probador:index'))
        self.assertContains(r, 'id="buscar"')
        self.assertContains(r, 'id="sinResultados"')

    def test_visor_tiene_flechas(self):
        self.guardar()
        r = self.client.get(reverse('probador:outfits'))
        self.assertContains(r, 'id="btnVisorAnt"')
        self.assertContains(r, 'id="btnVisorSig"')

    # ---------- Colores ----------
    def test_colores_dominantes_de_una_foto_lisa(self):
        from .colores import colores_dominantes
        colores = colores_dominantes(imagen('x.png', (200, 30, 30)))
        self.assertEqual(colores[0]['hex'], '#c81e1e')
        self.assertEqual(colores[0]['peso'], 1.0)

    def test_colores_usa_solo_la_prenda_si_hay_transparencia(self):
        from .colores import colores_dominantes
        im = Image.new('RGBA', (40, 40), (255, 255, 255, 0))  # fondo transparente blanco
        im.paste((10, 40, 120, 255), (10, 10, 30, 30))       # prenda azul
        buf = io.BytesIO(); im.save(buf, 'PNG')
        self.assertEqual(colores_dominantes(io.BytesIO(buf.getvalue()))[0]['hex'], '#0a2878')

    def test_colores_de_archivo_ilegible(self):
        from .colores import colores_dominantes
        self.assertEqual(colores_dominantes(io.BytesIO(b'no es imagen')), [])

    def test_colores_se_calculan_al_subir_y_al_cambiar_la_foto(self):
        self.subir()  # foto roja
        p = Prenda.objects.get()
        self.assertEqual(p.colores[0]['hex'], '#c81e1e')
        self.client.post(reverse('probador:editar_prenda', args=[p.slug]), {'imagen': imagen('n.png', (20, 160, 40))})
        p.refresh_from_db()
        self.assertEqual(p.colores[0]['hex'], '#14a028')

    def test_colores_no_se_recalculan_si_la_foto_no_cambia(self):
        self.subir()
        p = Prenda.objects.get()
        Prenda.objects.filter(pk=p.pk).update(colores=[{'hex': '#123456', 'peso': 1}])
        p = Prenda.objects.get()
        p.nombre = 'Otro nombre'
        p.save()
        p.refresh_from_db()
        self.assertEqual(p.colores[0]['hex'], '#123456')

    def test_paleta_outfit_junta_colores_parecidos(self):
        from .colores import paleta_outfit
        class P:
            def __init__(self, nombre, hex_): self.nombre, self.colores = nombre, ([{'hex': hex_}] if hex_ else [])
        paleta = paleta_outfit([P('Playera blanca', '#f0f0f0'), P('Tenis blancos', '#f4f2f0'), P('Pantalón', '#8e6b45'), P('Sin color', None)])
        self.assertEqual([c['hex'] for c in paleta], ['#f0f0f0', '#8e6b45'])
        self.assertEqual(paleta[0]['prendas'], ['Playera blanca', 'Tenis blancos'])

    def test_galeria_muestra_paleta_del_outfit(self):
        self.subir()
        self.guardar(prendas=['camisa_blanca_lisa'])
        r = self.client.get(reverse('probador:outfits'))
        self.assertContains(r, 'class="paleta"')
        self.assertContains(r, '--color:#c81e1e')

    def test_comando_calcular_colores(self):
        from django.core.management import call_command
        self.subir()
        Prenda.objects.update(colores=[])
        call_command('calcular_colores', stdout=io.StringIO(), stderr=io.StringIO())
        self.assertEqual(Prenda.objects.get().colores[0]['hex'], '#c81e1e')

    def test_guardar_prenda_con_foto_inexistente_no_falla(self):
        p = Prenda.objects.create(slug='fantasma', nombre='Fantasma', categoria='playera', imagen='prendas/playeras/no_existe.jpg')
        self.assertEqual(p.colores, [])

    def test_guardar_outfit_es_atomico_si_falla_al_asociar_prendas(self):
        from unittest import mock
        from django.db import OperationalError
        with mock.patch.object(Prenda.objects, 'filter', side_effect=OperationalError('no such column')):
            with self.assertRaises(OperationalError):
                self.guardar(prendas=['algo'])
        self.assertFalse(Outfit.objects.exists())
        carpeta = os.path.join(MEDIA_TMP, 'outfits')
        self.assertEqual(os.listdir(carpeta) if os.path.isdir(carpeta) else [], [])

    # ---------- Pantalla Agregar prenda ----------
    def test_agregar_tiene_barra_de_datos_pasos_y_vista_previa(self):
        r = self.client.get(reverse('probador:agregar'))
        html = r.content.decode()
        for fragmento in ('id="datos"', 'id="fname"', 'id="catSel"', 'id="btnUp"', 'id="btnSave"', 'id="previa"', 'id="previaColores"'):
            self.assertIn(fragmento, html)
        self.assertEqual(html.count('class="card paso"'), 4)
        self.assertIn('id="paso1" open', html)
        self.assertNotIn('id="top"', html)  # ya no hay segundo encabezado
        self.assertNotIn('class="savebar"', html)

    def test_editar_prenda_muestra_el_nombre_editable_y_la_categoria_fija(self):
        self.subir()
        r = self.client.get(reverse('probador:editar_prenda', args=['camisa_blanca_lisa']))
        self.assertContains(r, 'id="fname" value="Camisa blanca lisa"')
        self.assertContains(r, 'class="editando"')
        self.assertContains(r, 'Camisas')
        self.assertNotContains(r, 'id="catSel"')  # la categoría no se cambia al editar
        self.assertNotContains(r, 'id="btnUp"')

    # ---------- Tarjeta de outfit: mosaico + iconos ----------
    def test_tarjeta_outfit_mosaico_con_prendas_e_iconos(self):
        for i, cat in enumerate(['playera', 'pantalon', 'calzado', 'capa', 'sueter']):
            self.subir(nombre=f'Prenda {i}', categoria=cat)
        self.guardar(prendas=[f'prenda_{i}' for i in range(5)])
        o = Outfit.objects.get()
        r = self.client.get(reverse('probador:outfits'))
        html = r.content.decode()
        self.assertIn('class="mosaico n4"', html)        # máximo 4 fotos
        self.assertIn('<span class="extra">+1</span>', html)
        self.assertEqual(html.count('/media/prendas/'), 4)  # solo las 4 del mosaico
        self.assertIn(f'href="{reverse("probador:editar_outfit", args=[o.pk])}"', html)
        self.assertIn('class="ico eliminar"', html)
        self.assertIn(f'href="{o.imagen.url}" download', html)
        self.assertIn(f'href="{o.imagen.url}" class="ver-outfit"', html)  # clic abre el visor con la imagen completa
        # Orden del lienzo: capa, suéter, playera, pantalón (el calzado queda en el +1)
        mosaico = html[html.index('class="mosaico n4"'):html.index('class="extra"')]
        self.assertLess(mosaico.index('Prenda 3'), mosaico.index('Prenda 4'))
        self.assertLess(mosaico.index('Prenda 4'), mosaico.index('Prenda 0'))
        self.assertNotIn('Prenda 2"', mosaico)

    def test_tarjeta_outfit_sin_prendas_usa_la_imagen(self):
        self.guardar()
        o = Outfit.objects.get()
        r = self.client.get(reverse('probador:outfits'))
        self.assertContains(r, 'class="mosaico n1 sin-prendas"')
        self.assertContains(r, 'Sin prendas asociadas')
        self.assertContains(r, 'Sin etiquetas')

@override_settings(MEDIA_ROOT=MEDIA_TMP)
class RenombrarPrendaTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def tearDown(self):
        for hijo in os.listdir(MEDIA_TMP):
            shutil.rmtree(os.path.join(MEDIA_TMP, hijo), ignore_errors=True)

    def subir(self, nombre, categoria='camisa'):
        self.client.post(reverse('probador:agregar'), {'nombre': nombre, 'categoria': categoria, 'imagen': imagen()})
        return Prenda.objects.get(nombre=nombre)

    def editar(self, slug, **datos):
        return self.client.post(reverse('probador:editar_prenda', args=[slug]), {'imagen': imagen('n.png'), **datos})

    def test_cambiar_el_nombre_cambia_el_identificador_y_mueve_la_foto(self):
        p = self.subir('Camisa blanca')
        pk, vieja = p.pk, p.imagen.name
        r = self.editar('camisa_blanca', nombre='Camisa azul')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['slug'], 'camisa_azul')
        p = Prenda.objects.get(pk=pk)
        self.assertEqual((p.nombre, p.slug, p.categoria), ('Camisa azul', 'camisa_azul', 'camisa'))
        self.assertEqual(p.imagen.name, 'prendas/camisas/camisa_azul.png')
        self.assertTrue(p.imagen.storage.exists(p.imagen.name))
        self.assertFalse(p.imagen.storage.exists(vieja))  # no queda la foto con el nombre viejo
        self.assertEqual(Prenda.objects.count(), 1)

    def test_los_outfits_guardados_conservan_la_prenda_renombrada(self):
        p = self.subir('Camisa blanca')
        o = Outfit.objects.create(imagen='outfits/x.jpg')
        o.prendas.set([p])
        self.editar('camisa_blanca', nombre='Camisa azul')
        self.assertEqual([x.nombre for x in o.prendas.all()], ['Camisa azul'])

    def test_la_direccion_vieja_deja_de_existir_y_la_nueva_funciona(self):
        self.subir('Camisa blanca')
        self.editar('camisa_blanca', nombre='Camisa azul')
        self.assertEqual(self.client.get(reverse('probador:editar_prenda', args=['camisa_blanca'])).status_code, 404)
        r = self.client.get(reverse('probador:editar_prenda', args=['camisa_azul']))
        self.assertContains(r, 'id="fname" value="Camisa azul"')

    def test_el_mensaje_de_exito_usa_el_nombre_nuevo(self):
        self.subir('Camisa blanca')
        self.editar('camisa_blanca', nombre='Camisa azul')
        self.assertContains(self.client.get(reverse('probador:prendas')), 'Se guardaron los cambios de «Camisa azul»')

    def test_cambiar_solo_mayusculas_o_acentos_conserva_el_identificador(self):
        self.subir('Camisa blanca')
        r = self.editar('camisa_blanca', nombre='  CAMISA Blanca  ')
        self.assertEqual(r.status_code, 200)
        p = Prenda.objects.get()
        self.assertEqual((p.nombre, p.slug), ('CAMISA Blanca', 'camisa_blanca'))
        self.assertEqual(p.imagen.name, 'prendas/camisas/camisa_blanca.png')

    def test_sin_mandar_nombre_se_conserva(self):
        self.subir('Camisa blanca')
        self.assertEqual(self.editar('camisa_blanca').status_code, 200)
        self.assertEqual(Prenda.objects.get().nombre, 'Camisa blanca')

    def test_no_se_puede_usar_el_nombre_de_otra_prenda(self):
        self.subir('Camisa blanca')
        otra = self.subir('Camisa azul')
        r = self.editar('camisa_azul', nombre='camisa BLANCA')
        self.assertEqual(r.status_code, 400)
        self.assertIn('Ya existe la prenda "Camisa blanca"', r.json()['error'])
        otra.refresh_from_db()
        self.assertEqual((otra.nombre, otra.slug), ('Camisa azul', 'camisa_azul'))
        self.assertTrue(otra.imagen.storage.exists(otra.imagen.name))  # la foto original sigue ahí

    def test_nombres_invalidos_no_cambian_nada_ni_borran_la_foto(self):
        p = self.subir('Camisa blanca')
        for malo in ('', '   ', '!!!', 'x' * 121):
            r = self.editar('camisa_blanca', nombre=malo)
            self.assertEqual(r.status_code, 400, repr(malo))
        p.refresh_from_db()
        self.assertEqual((p.nombre, p.slug), ('Camisa blanca', 'camisa_blanca'))
        self.assertTrue(p.imagen.storage.exists(p.imagen.name))
