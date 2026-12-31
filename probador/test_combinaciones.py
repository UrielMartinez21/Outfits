"""Pruebas de las reglas de combinación: clasificación de color, atributos de las prendas y avisos.js."""
import io
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .atributos import es_mezclilla, sugerir_atributos
from .colores import PALETA_ROPA, clasificar_color, hex_principal, paleta_outfit
from .models import Prenda

MEDIA_TMP = tempfile.mkdtemp(prefix='probador_comb_')
AVISOS_JS = Path(settings.BASE_DIR) / 'static' / 'js' / 'probador' / 'avisos.js'


def _node():
    return shutil.which('node')


def imagen(color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new('RGB', (30, 40), color).save(buf, 'PNG')
    return SimpleUploadedFile('f.png', buf.getvalue(), content_type='image/png')


class ClasificarColorTests(SimpleTestCase):
    def test_neutros(self):
        self.assertEqual(clasificar_color('#1a1a1a')['tono'], 'negro')
        self.assertEqual(clasificar_color('#f2f2f2')['tono'], 'blanco')
        self.assertEqual(clasificar_color('#808080')['tono'], 'gris')
        self.assertEqual(clasificar_color('#1b2a4a')['tono'], 'marino')
        for hex_ in ('#1a1a1a', '#f2f2f2', '#808080', '#1b2a4a'):
            c = clasificar_color(hex_)
            self.assertEqual(c['familia'], 'neutro')
            self.assertFalse(c['fuerte'])

    def test_tierra(self):
        for hex_ in ('#694c35', '#dacfb1', '#86705a'):  # café, crema, camel
            self.assertEqual(clasificar_color(hex_)['familia'], 'tierra', hex_)

    def test_colores_y_fuerza(self):
        rojo = clasificar_color('#d01c28')
        self.assertEqual((rojo['tono'], rojo['familia'], rojo['fuerte']), ('rojo', 'color', True))
        vino = clasificar_color('#723d4b')
        self.assertEqual((vino['tono'], vino['fuerte']), ('rojo', False))
        self.assertEqual(clasificar_color('#2e8b3a')['tono'], 'verde')
        self.assertEqual(clasificar_color('#2f5fd0')['tono'], 'azul')
        self.assertEqual(clasificar_color('#7a3fc0')['tono'], 'morado')
        self.assertEqual(clasificar_color('#e0509a')['tono'], 'rosa')
        self.assertEqual(clasificar_color('#ee7d12')['tono'], 'naranja')
        self.assertEqual(clasificar_color('#f0d020')['tono'], 'amarillo')


class PaletaRopaTests(SimpleTestCase):
    # Familia y tono que debe tener cada color con nombre al clasificarlo.
    ESPERADO = {
        'Negro': ('neutro', 'negro'), 'Gris oscuro': ('neutro', 'gris'), 'Gris': ('neutro', 'gris'),
        'Blanco': ('neutro', 'blanco'), 'Azul marino': ('neutro', 'marino'), 'Azul rey': ('color', 'azul'),
        'Azul claro': ('color', 'azul'), 'Verde': ('color', 'verde'), 'Verde olivo': ('color', 'verde'),
        'Café': ('tierra', None), 'Camel': ('tierra', None), 'Beige': ('tierra', None), 'Crema': ('tierra', None),
        'Rojo': ('color', 'rojo'), 'Vino': ('color', 'rojo'), 'Naranja': ('color', 'naranja'),
        'Amarillo': ('color', 'amarillo'), 'Morado': ('color', 'morado'), 'Rosa': ('color', 'rosa'),
    }

    def test_cada_color_con_nombre_se_clasifica_como_dice_su_nombre(self):
        self.assertEqual({n for n, _ in PALETA_ROPA}, set(self.ESPERADO))
        for nombre, hex_ in PALETA_ROPA:
            familia, tono = self.ESPERADO[nombre]
            c = clasificar_color(hex_)
            self.assertEqual(c['familia'], familia, nombre)
            if tono:
                self.assertEqual(c['tono'], tono, nombre)

    def test_solo_los_colores_vivos_son_fuertes(self):
        fuertes = {n for n, h in PALETA_ROPA if clasificar_color(h)['fuerte']}
        self.assertEqual(fuertes, {'Azul rey', 'Verde', 'Rojo', 'Naranja', 'Amarillo', 'Morado'})

    def test_hex_principal_prefiere_el_color_elegido(self):
        class P:
            colores = [{'hex': '#808080', 'peso': 1}]
            color_manual = ''
        self.assertEqual(hex_principal(P), '#808080')
        P.color_manual = '#1b2a4a'
        self.assertEqual(hex_principal(P), '#1b2a4a')
        P.colores = []
        P.color_manual = ''
        self.assertIsNone(hex_principal(P))

    def test_paleta_del_outfit_usa_el_color_elegido(self):
        class P:
            def __init__(self, nombre, auto, manual):
                self.nombre, self.colores, self.color_manual = nombre, [{'hex': auto}], manual
        paleta = paleta_outfit([P('Suéter', '#575a60', '#1b2a4a')])
        self.assertEqual(paleta[0]['hex'], '#1b2a4a')

class AtributosSugeridosTests(SimpleTestCase):
    def test_estampado_segun_el_nombre(self):
        self.assertEqual(sugerir_atributos('Camisa de cuadros', 'camisa')['estampado'], 'cuadros')
        self.assertEqual(sugerir_atributos('Sobrecamisa de franela roja', 'capa')['estampado'], 'cuadros')
        self.assertEqual(sugerir_atributos('Suéter de rayas', 'sueter')['estampado'], 'rayas')
        self.assertEqual(sugerir_atributos('Suéter de bloques azul', 'sueter')['estampado'], 'bloques')
        self.assertEqual(sugerir_atributos('Playera estampada', 'playera')['estampado'], 'dibujo')
        self.assertEqual(sugerir_atributos('Playera blanca', 'playera')['estampado'], 'liso')

    def test_formalidad_segun_categoria_y_nombre(self):
        f = lambda n, c: sugerir_atributos(n, c)['formalidad']
        self.assertEqual(f('Hoodie rojo', 'sudadera'), 'deportivo')
        self.assertEqual(f('Zapatos derby negros', 'calzado'), 'smart')
        self.assertEqual(f('Zapatos Oxford', 'calzado'), 'formal')
        self.assertEqual(f('Tenis blancos', 'calzado'), 'casual')
        self.assertEqual(f('Cortavientos amarillo', 'capa'), 'deportivo')
        self.assertEqual(f('Pantalón jogger', 'pantalon'), 'deportivo')
        self.assertEqual(f('Camisa blanca lisa', 'camisa'), 'smart')
        self.assertEqual(f('Camisa de cuadros', 'camisa'), 'casual')

    def test_abrigo(self):
        a = lambda n, c: sugerir_atributos(n, c)['abrigo']
        self.assertEqual(a('Playera negra', 'playera'), 'ligera')
        self.assertEqual(a('Chaqueta acolchada negra', 'capa'), 'gruesa')
        self.assertEqual(a('Cortavientos', 'capa'), 'ligera')
        self.assertEqual(a('Suéter de lana', 'sueter'), 'gruesa')

    def test_sin_datos_devuelve_valores_validos(self):
        self.assertEqual(sugerir_atributos('', ''), {'formalidad': 'casual', 'estampado': 'liso', 'abrigo': 'media'})

    def test_es_mezclilla(self):
        self.assertTrue(es_mezclilla('Chaqueta de mezclilla azul'))
        self.assertTrue(es_mezclilla('Jean gris oscuro'))
        self.assertTrue(es_mezclilla('Pantalón denim'))
        self.assertFalse(es_mezclilla('Playera blanca'))


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class AtributosEnVistasTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def tearDown(self):
        for hijo in os.listdir(MEDIA_TMP):
            shutil.rmtree(os.path.join(MEDIA_TMP, hijo), ignore_errors=True)

    def subir(self, nombre, categoria, **extra):
        return self.client.post(reverse('probador:agregar'), {
            'nombre': nombre, 'categoria': categoria, 'imagen': imagen(), **extra,
        })

    def test_al_subir_sin_datos_se_usa_la_sugerencia(self):
        self.assertEqual(self.subir('Camisa de cuadros roja', 'camisa').status_code, 200)
        p = Prenda.objects.get()
        self.assertEqual((p.formalidad, p.estampado, p.abrigo), ('casual', 'cuadros', 'ligera'))

    def test_al_subir_gana_lo_que_elige_el_usuario(self):
        self.subir('Camisa de cuadros roja', 'camisa', formalidad='formal', estampado='liso', abrigo='gruesa')
        p = Prenda.objects.get()
        self.assertEqual((p.formalidad, p.estampado, p.abrigo), ('formal', 'liso', 'gruesa'))

    def test_al_subir_rechaza_valores_invalidos(self):
        r = self.subir('Camisa', 'camisa', formalidad='elegantisimo')
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Prenda.objects.exists())

    def test_reemplazar_conserva_lo_que_no_se_manda(self):
        self.subir('Camisa lisa', 'camisa', abrigo='gruesa')
        self.subir('Camisa lisa', 'camisa', reemplazar='1')
        self.assertEqual(Prenda.objects.get().abrigo, 'gruesa')

    def test_editar_prenda_cambia_los_datos_y_sin_ellos_los_conserva(self):
        self.subir('Camisa lisa', 'camisa', formalidad='formal')
        url = reverse('probador:editar_prenda', args=['camisa_lisa'])
        r = self.client.post(url, {'imagen': imagen(), 'estampado': 'rayas'})
        self.assertEqual(r.status_code, 200)
        p = Prenda.objects.get()
        self.assertEqual((p.formalidad, p.estampado), ('formal', 'rayas'))
        r = self.client.post(url, {'imagen': imagen(), 'abrigo': 'inexistente'})
        self.assertEqual(r.status_code, 400)

    def test_pantallas_de_agregar_y_editar_muestran_los_datos(self):
        r = self.client.get(reverse('probador:agregar'))
        for id_ in ('fFormalidad', 'fEstampado', 'fAbrigo'):
            self.assertContains(r, f'id="{id_}"')
        self.assertContains(r, 'id="sugerir"')
        self.subir('Camisa lisa', 'camisa', formalidad='formal', abrigo='gruesa')
        r = self.client.get(reverse('probador:editar_prenda', args=['camisa_lisa']))
        self.assertContains(r, '<option value="formal" selected>')
        self.assertContains(r, '<option value="gruesa" selected>')
        self.assertNotContains(r, 'id="sugerir"')

    def test_color_manual_al_subir_y_se_normaliza(self):
        self.subir('Suéter azul', 'sueter', color_manual='#1B2A4A')
        p = Prenda.objects.get()
        self.assertEqual(p.color_manual, '#1b2a4a')
        self.assertEqual(p.color_principal['tono'], 'marino')
        self.assertNotEqual(p.color_detectado, '#1b2a4a')  # la foto sigue guardando el detectado

    def test_sin_color_manual_se_usa_el_detectado(self):
        self.subir('Playera roja', 'playera')
        p = Prenda.objects.get()
        self.assertEqual(p.color_manual, '')
        self.assertEqual(p.color_principal['hex'], p.color_detectado)

    def test_color_manual_invalido_se_rechaza(self):
        for malo in ('rojo', '#12345', '#gggggg', 'url(x)'):
            self.assertEqual(self.subir('Playera', 'playera', color_manual=malo).status_code, 400, malo)
        self.assertFalse(Prenda.objects.exists())

    def test_editar_prenda_cambia_conserva_y_quita_el_color_manual(self):
        self.subir('Suéter', 'sueter', color_manual='#1b2a4a')
        url = reverse('probador:editar_prenda', args=['sueter'])
        self.client.post(url, {'imagen': imagen()})  # sin el campo: se conserva
        self.assertEqual(Prenda.objects.get().color_manual, '#1b2a4a')
        self.client.post(url, {'imagen': imagen(), 'color_manual': '#c0242f'})
        self.assertEqual(Prenda.objects.get().color_manual, '#c0242f')
        self.client.post(url, {'imagen': imagen(), 'color_manual': ''})  # Automático
        self.assertEqual(Prenda.objects.get().color_manual, '')
        r = self.client.post(url, {'imagen': imagen(), 'color_manual': 'azul'})
        self.assertEqual(r.status_code, 400)

    def test_reemplazar_conserva_el_color_si_no_se_manda(self):
        self.subir('Suéter', 'sueter', color_manual='#1b2a4a')
        self.subir('Suéter', 'sueter', reemplazar='1')
        self.assertEqual(Prenda.objects.get().color_manual, '#1b2a4a')

    def test_catalogo_usa_el_color_elegido(self):
        self.subir('Suéter', 'sueter', color_manual='#c0242f')
        item = self.client.get(reverse('probador:index')).context['catalogo']['items'][0]
        self.assertEqual(item['color'], {'hex': '#c0242f', 'tono': 'rojo', 'familia': 'color', 'fuerte': True})

    def test_pantallas_muestran_los_colores_con_nombre(self):
        r = self.client.get(reverse('probador:agregar'))
        self.assertContains(r, 'id="fColorManual"')
        self.assertContains(r, 'Azul marino')
        self.assertContains(r, 'data-hex=""')  # opción Automático
        self.subir('Suéter', 'sueter', color_manual='#1b2a4a')
        r = self.client.get(reverse('probador:editar_prenda', args=['sueter']))
        self.assertContains(r, 'id="fColorManual" value="#1b2a4a"')
        self.assertContains(r, f'style="--color:{Prenda.objects.get().color_detectado}"')
    def test_probador_carga_las_sugerencias_para_completar(self):
        html = self.client.get(reverse('probador:index')).content.decode()
        self.assertIn('id="sugerencias"', html)
        self.assertIn('js/probador/sugerencias.js', html)
        # Se carga después de avisos.js (usa sus funciones) y antes de app.js (que la llama).
        self.assertIn('id="puntaje"', html)
        self.assertLess(html.index('probador/avisos.js'), html.index('probador/puntaje.js'))
        self.assertLess(html.index('probador/puntaje.js'), html.index('probador/sugerencias.js'))
        self.assertLess(html.index('probador/sugerencias.js'), html.index('probador/app.js'))
    def test_agregar_tiene_aviso_visible_y_reinicia_el_formulario_al_guardar(self):
        r = self.client.get(reverse('probador:agregar'))
        self.assertContains(r, 'id="toast"')
        js = (Path(settings.BASE_DIR) / 'static' / 'js' / 'probador' / 'agregar.js').read_text(encoding='utf-8')
        # El aviso se muestra en éxito y en error, y solo el éxito reinicia el formulario.
        self.assertIn("aviso('\\u00ab' + nombre + '\\u00bb se guard\\u00f3 correctamente", js)
        self.assertIn("aviso('No se pudo guardar: ' + motivo, 'error')", js)
        self.assertLess(js.index('reiniciarFormulario();\n      status('), js.index("'ok');"))
    def test_endpoint_de_sugerencia(self):
        r = self.client.get(reverse('probador:sugerir_atributos'), {'nombre': 'Suéter de rayas', 'categoria': 'sueter'})
        self.assertEqual(r.json(), {'formalidad': 'casual', 'estampado': 'rayas', 'abrigo': 'media'})
        r = self.client.get(reverse('probador:sugerir_atributos'), {'nombre': 'x', 'categoria': 'no-existe'})
        self.assertEqual(r.status_code, 200)

    def test_catalogo_incluye_datos_para_las_reglas(self):
        self.subir('Jean gris', 'pantalon')
        item = self.client.get(reverse('probador:index')).context['catalogo']['items'][0]
        self.assertEqual((item['formalidad'], item['estampado'], item['abrigo']), ('casual', 'liso', 'media'))
        self.assertTrue(item['denim'])
        self.assertEqual(item['color']['hex'], Prenda.objects.get().colores[0]['hex'])
        self.assertIn(item['color']['familia'], ('neutro', 'tierra', 'color'))


def _prenda(cat, nombre, hex_=None, **extra):
    base = {'id': nombre.lower().replace(' ', '_'), 'cat': cat, 'name': nombre,
            'color': clasificar_color(hex_) if hex_ else None,
            'formalidad': 'casual', 'estampado': 'liso', 'abrigo': 'media', 'denim': False}
    base.update(extra)
    return base


class AvisosJsTests(SimpleTestCase):
    """Ejecuta avisos.js con Node, igual que lo hace el navegador (función pura)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not _node():
            from unittest import SkipTest
            raise SkipTest('Node.js no está instalado.')

    def avisos(self, *prendas):
        script = (
            "const vm=require('vm'),fs=require('fs');const c={};vm.createContext(c);"
            f"vm.runInContext(fs.readFileSync({json.dumps(str(AVISOS_JS))},'utf8'),c);"
            "const items=JSON.parse(fs.readFileSync(0,'utf8'));"
            "process.stdout.write(JSON.stringify(c.calcularAvisos(new Set(items.map(i=>i.id)),items)));"
        )
        r = subprocess.run([_node(), '-e', script], input=json.dumps(prendas), capture_output=True,
                           text=True, encoding='utf-8', check=True)
        return json.loads(r.stdout)

    def base(self):
        """Pantalón y calzado neutros para que no salgan los avisos de «falta»."""
        return [_prenda('pantalon', 'Pantalón negro', '#1a1a1a'), _prenda('calzado', 'Tenis blancos', '#f2f2f2')]

    def hay(self, avisos, texto):
        self.assertTrue(any(texto in a for a in avisos), f'{texto!r} no está en {avisos}')

    def test_outfit_neutro_no_tiene_avisos(self):
        self.assertEqual(self.avisos(*self.base(), _prenda('playera', 'Playera blanca', '#f2f2f2')), [])

    def test_avisa_si_falta_pantalon_o_calzado(self):
        avisos = self.avisos(_prenda('playera', 'Playera blanca', '#f2f2f2'))
        self.assertIn('Falta el pantalón.', avisos)
        self.assertIn('Falta el calzado.', avisos)

    def test_dos_prendas_del_mismo_color_fuerte(self):
        avisos = self.avisos(*self.base(), _prenda('playera', 'Playera roja', '#d01c28'), _prenda('capa', 'Chaqueta roja', '#c01020'))
        self.hay(avisos, 'prendas de color rojo juntas')

    def test_dos_colores_fuertes_distintos_compiten(self):
        avisos = self.avisos(*self.base(), _prenda('playera', 'Playera roja', '#d01c28'), _prenda('capa', 'Chaqueta azul', '#2f5fd0'))
        self.hay(avisos, 'Compiten entre sí')

    def test_rojo_con_verde_choca_aunque_no_sean_fuertes(self):
        avisos = self.avisos(*self.base(), _prenda('sudadera', 'Sudadera vino', '#723d4b'), _prenda('capa', 'Chaqueta verde', '#5a7a4a'))
        self.hay(avisos, 'El rojo con el verde no combina bien')
        self.assertFalse(any('Compiten' in a for a in avisos))

    def test_un_solo_color_fuerte_con_neutros_esta_bien(self):
        self.assertEqual(self.avisos(*self.base(), _prenda('playera', 'Playera roja', '#d01c28')), [])

    def test_prenda_sin_colores_no_rompe(self):
        self.assertEqual(self.avisos(*self.base(), _prenda('playera', 'Playera nueva')), [])

    def test_poco_contraste_entre_prenda_y_pantalon(self):
        avisos = self.avisos(_prenda('calzado', 'Tenis blancos', '#f2f2f2'), _prenda('pantalon', 'Pantalón camel', '#a07850'),
                             _prenda('playera', 'Playera café', '#a47a52'))
        self.hay(avisos, 'casi del mismo color')

    def test_dos_estampados(self):
        avisos = self.avisos(*self.base(), _prenda('camisa', 'Camisa a cuadros', estampado='cuadros'),
                             _prenda('sueter', 'Suéter de rayas', estampado='rayas'))
        self.hay(avisos, 'Demasiado patrón')
        self.hay(avisos, 'Camisa a cuadros (cuadros) y Suéter de rayas (rayas)')

    def test_un_estampado_con_lisos_esta_bien(self):
        self.assertEqual(self.avisos(*self.base(), _prenda('camisa', 'Camisa a cuadros', estampado='cuadros')), [])

    def test_formalidad_distinta(self):
        avisos = self.avisos(_prenda('pantalon', 'Pantalón negro', '#1a1a1a'),
                             _prenda('calzado', 'Derby negros', '#1a1a1a', formalidad='smart'),
                             _prenda('sudadera', 'Hoodie gris', '#808080', formalidad='deportivo'))
        self.hay(avisos, 'Derby negros (smart casual) con Hoodie gris (deportivo)')

    def test_formalidad_con_un_nivel_de_diferencia_esta_bien(self):
        self.assertEqual(self.avisos(_prenda('pantalon', 'Pantalón negro', '#1a1a1a'),
                                     _prenda('calzado', 'Derby negros', '#1a1a1a', formalidad='smart'),
                                     _prenda('playera', 'Playera blanca', '#f2f2f2')), [])

    def test_dos_prendas_de_mezclilla_en_lavados_distintos(self):
        avisos = self.avisos(_prenda('calzado', 'Tenis blancos', '#f2f2f2'),
                             _prenda('pantalon', 'Jean oscuro', '#303a48', denim=True),
                             _prenda('capa', 'Chaqueta de mezclilla clara', '#8fb0d8', denim=True))
        self.hay(avisos, 'lavados distintos')

    def test_mezclilla_del_mismo_tono_esta_bien(self):
        avisos = self.avisos(_prenda('calzado', 'Tenis blancos', '#f2f2f2'),
                             _prenda('pantalon', 'Jean', '#4a6fa5', denim=True),
                             _prenda('capa', 'Chaqueta de mezclilla', '#4d72a8', denim=True))
        self.assertFalse(any('lavados' in a for a in avisos))

    def test_tres_prendas_gruesas(self):
        avisos = self.avisos(*self.base(), _prenda('capa', 'Abrigo', abrigo='gruesa'),
                             _prenda('sueter', 'Suéter de lana', abrigo='gruesa'), _prenda('camisa', 'Franela', abrigo='gruesa'))
        self.hay(avisos, '3 prendas gruesas')

    def test_prendas_repetidas_por_categoria(self):
        avisos = self.avisos(*self.base(), _prenda('sueter', 'Suéter A'), _prenda('sueter', 'Suéter B'),
                             _prenda('sudadera', 'Sudadera A'), _prenda('sudadera', 'Sudadera B'),
                             _prenda('capa', 'Capa A'), _prenda('capa', 'Capa B'))
        self.hay(avisos, 'Dos suéteres')
        self.hay(avisos, 'Dos sudaderas')
        self.hay(avisos, 'Varias capas')


class OutfitJsTests(SimpleTestCase):
    """«Completa tu outfit» y puntaje: ejecuta avisos.js, puntaje.js y sugerencias.js con Node en un mismo contexto."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not _node():
            from unittest import SkipTest
            raise SkipTest('Node.js no está instalado.')

    def js(self, expresion, **datos):
        archivos = [str(AVISOS_JS.with_name(n)) for n in ('avisos.js', 'puntaje.js', 'sugerencias.js')]
        script = (
            "const vm=require('vm'),fs=require('fs');const c={};vm.createContext(c);"
            f"for (const f of {json.dumps(archivos)}) vm.runInContext(fs.readFileSync(f,'utf8'),c);"
            "c.D=JSON.parse(fs.readFileSync(0,'utf8'));"
            f"process.stdout.write(JSON.stringify(vm.runInContext({json.dumps(expresion)},c)));"
        )
        r = subprocess.run([_node(), '-e', script], input=json.dumps(datos), capture_output=True,
                           text=True, encoding='utf-8', check=True)
        return json.loads(r.stdout)

    def nombres(self, opciones):
        return [o['item']['name'] for o in opciones]

    def test_sin_prendas_no_se_sugiere_nada(self):
        self.assertEqual(self.js('categoriasPorCompletar(D.e)', e=[]), [])
        self.assertEqual(self.js('sugerirParaCompletar(D.e, D.c)', e=[], c=[_prenda('pantalon', 'Jean')]), [])

    def test_categorias_por_completar(self):
        f = lambda *p: self.js('categoriasPorCompletar(D.e)', e=list(p))
        self.assertEqual(f(_prenda('playera', 'P')), ['pantalon', 'calzado', 'capa'])
        self.assertEqual(f(_prenda('pantalon', 'J')), ['calzado'])  # sin torso no se pide capa
        self.assertEqual(f(_prenda('playera', 'P'), _prenda('pantalon', 'J')), ['calzado', 'capa'])
        self.assertEqual(f(_prenda('playera', 'P'), _prenda('pantalon', 'J'), _prenda('calzado', 'T'), _prenda('capa', 'C')), [])

    def test_ordena_de_menos_a_mas_avisos(self):
        elegidas = [_prenda('sudadera', 'Hoodie gris', '#808080', formalidad='deportivo')]
        catalogo = [_prenda('calzado', 'Derby negros', '#1a1a1a', formalidad='smart'),
                    _prenda('calzado', 'Tenis blancos', '#f2f2f2')]
        r = self.js("sugerirPrendas(D.e, D.c, 'calzado')", e=elegidas, c=catalogo)
        self.assertEqual(self.nombres(r), ['Tenis blancos', 'Derby negros'])
        self.assertEqual((r[0]['puntaje'], r[0]['avisos']), (100, []))
        self.assertEqual(r[1]['puntaje'], 75)
        self.assertIn('formalidad', r[1]['motivo'])  # el motivo es el aviso que trae

    def test_no_cuenta_los_avisos_que_el_outfit_ya_tenia(self):
        elegidas = [_prenda('camisa', 'Camisa a cuadros', estampado='cuadros'),
                    _prenda('sueter', 'Suéter de rayas', estampado='rayas')]
        catalogo = [_prenda('pantalon', 'Jean liso', '#303a48'), _prenda('pantalon', 'Pantalón a rayas', estampado='rayas')]
        r = self.js("sugerirPrendas(D.e, D.c, 'pantalon')", e=elegidas, c=catalogo)
        self.assertEqual(self.nombres(r), ['Jean liso', 'Pantalón a rayas'])
        self.assertEqual(r[0]['avisos'], [])
        self.assertEqual(len(r[1]['avisos']), 1)  # su estampado empeora el aviso de «demasiado patrón»

    def test_no_sugiere_prendas_ya_elegidas_ni_de_otra_categoria(self):
        jean = _prenda('pantalon', 'Jean')
        catalogo = [jean, _prenda('pantalon', 'Chino'), _prenda('calzado', 'Tenis')]
        r = self.js("sugerirPrendas(D.e, D.c, 'pantalon')", e=[jean, _prenda('playera', 'P')], c=catalogo)
        self.assertEqual(self.nombres(r), ['Chino'])

    def test_empate_prefiere_neutros_y_luego_color_suave(self):
        elegidas = [_prenda('playera', 'Playera blanca', '#f2f2f2')]
        catalogo = [_prenda('pantalon', 'Pantalón rojo', '#d01c28'), _prenda('pantalon', 'Pantalón café', '#6b4a30'),
                    _prenda('pantalon', 'Pantalón negro', '#1a1a1a')]
        r = self.js("sugerirPrendas(D.e, D.c, 'pantalon')", e=elegidas, c=catalogo)
        self.assertEqual(self.nombres(r), ['Pantalón negro', 'Pantalón café', 'Pantalón rojo'])

    def test_color_fuerte_repetido_baja_al_final(self):
        elegidas = [_prenda('sudadera', 'Hoodie rojo', '#d01c28')]
        catalogo = [_prenda('pantalon', 'Pantalón azul rey', '#2f5fd0'), _prenda('pantalon', 'Jean gris', '#808080')]
        r = self.js("sugerirPrendas(D.e, D.c, 'pantalon')", e=elegidas, c=catalogo)
        self.assertEqual(self.nombres(r), ['Jean gris', 'Pantalón azul rey'])
        self.assertIn('Compiten', r[1]['motivo'])

    def test_motivos_positivos(self):
        elegidas = [_prenda('playera', 'Playera blanca', '#f2f2f2')]
        catalogo = [_prenda('pantalon', 'Neutro', '#1a1a1a'), _prenda('calzado', 'Tierra', '#6b4a30'),
                    _prenda('capa', 'Fuerte', '#d01c28'), _prenda('capa', 'Sin color')]
        m = lambda cat: self.js(f"sugerirPrendas(D.e, D.c, '{cat}')[0].motivo", e=elegidas, c=catalogo)
        self.assertEqual(m('pantalon'), 'Color neutro: combina sin competir.')
        self.assertEqual(m('calzado'), 'Tono tierra: suma sin competir.')
        r = self.js("sugerirPrendas(D.e, D.c, 'capa')", e=elegidas, c=catalogo)
        self.assertEqual({o['item']['name']: o['motivo'] for o in r},
                         {'Fuerte': 'Aporta el único color fuerte del outfit.', 'Sin color': 'No choca con lo que elegiste.'})

    def test_limite_de_opciones_y_categorias_vacias(self):
        catalogo = [_prenda('pantalon', f'Pantalón {i}') for i in range(7)]
        elegidas = [_prenda('playera', 'P'), _prenda('calzado', 'T'), _prenda('capa', 'C')]
        r = self.js("sugerirParaCompletar(D.e, D.c)", e=elegidas, c=catalogo)
        self.assertEqual([s['cat'] for s in r], ['pantalon'])  # calzado y capa no tienen candidatas
        self.assertEqual(len(r[0]['opciones']), 4)
        self.assertEqual(len(self.js("sugerirPrendas(D.e, D.c, 'pantalon', 2)", e=elegidas, c=catalogo)), 2)

    def test_calcular_avisos_sigue_igual_con_los_faltantes_primero(self):
        elegidas = [_prenda('camisa', 'Camisa a cuadros', estampado='cuadros'), _prenda('sueter', 'Suéter de rayas', estampado='rayas')]
        r = self.js('calcularAvisos(null, D.e)', e=elegidas)
        self.assertEqual(r[:2], ['Falta el pantalón.', 'Falta el calzado.'])
        self.assertEqual(len(r), 3)
        self.assertEqual(self.js('avisosDeCombinacion(D.e)', e=elegidas), r[2:])

    # ---------- Puntaje y explicación ----------
    def evaluar(self, *prendas):
        return self.js('evaluarOutfit(D.e)', e=list(prendas))

    def completo(self):
        return [_prenda('pantalon', 'Pantalón negro', '#1a1a1a'), _prenda('calzado', 'Tenis blancos', '#f2f2f2')]

    def test_outfit_sin_avisos_saca_100(self):
        ev = self.evaluar(*self.completo(), _prenda('playera', 'Playera blanca', '#f2f2f2'))
        self.assertEqual((ev['puntaje'], ev['nivel'], ev['veredicto']), (100, 'muy-bien', 'Muy buena combinación'))
        self.assertEqual((ev['avisos'], ev['faltantes']), ([], []))

    def test_cada_aviso_resta_25_y_cada_faltante_10(self):
        dos_patrones = [_prenda('camisa', 'Camisa a cuadros', estampado='cuadros'), _prenda('sueter', 'Suéter de rayas', estampado='rayas')]
        ev = self.evaluar(*self.completo(), *dos_patrones)
        self.assertEqual((ev['puntaje'], ev['nivel']), (75, 'bien'))
        ev = self.evaluar(*dos_patrones)  # 1 aviso + falta pantalón y calzado
        self.assertEqual((ev['puntaje'], ev['nivel']), (55, 'mejorable'))
        self.assertEqual(len(ev['faltantes']), 2)

    def test_niveles_segun_el_puntaje(self):
        nivel = lambda *p: self.js('evaluarOutfit(D.e).nivel', e=list(p))
        tres_capas = [_prenda('capa', 'A'), _prenda('capa', 'B')]  # 1 aviso: varias capas
        self.assertEqual(nivel(*self.completo(), *tres_capas), 'bien')
        dos_sueteres_y_capas = tres_capas + [_prenda('sueter', 'S1'), _prenda('sueter', 'S2')]  # 2 avisos
        self.assertEqual(nivel(*self.completo(), *dos_sueteres_y_capas), 'mejorable')
        muchos = dos_sueteres_y_capas + [_prenda('sudadera', 'H1'), _prenda('sudadera', 'H2')]  # 3 avisos
        self.assertEqual(nivel(*self.completo(), *muchos), 'mal')

    def test_el_puntaje_nunca_baja_de_cero(self):
        self.assertEqual(self.js('puntajeDeAvisos(10, 5)'), 0)

    def test_incompleto_sin_choques(self):
        ev = self.evaluar(_prenda('playera', 'Playera blanca', '#f2f2f2'))
        self.assertEqual((ev['puntaje'], ev['nivel']), (80, 'incompleto'))
        self.assertIn('falta completar', ev['veredicto'])

    def test_acierto_neutros_equilibran_el_color_fuerte(self):
        ev = self.evaluar(*self.completo(), _prenda('sudadera', 'Hoodie rojo', '#d01c28'))
        self.assertIn('Los neutros (Pantalón negro y Tenis blancos) equilibran el rojo de Hoodie rojo.', ev['aciertos'])

    def test_acierto_paleta_de_neutros_y_tierra(self):
        ev = self.evaluar(*self.completo(), _prenda('playera', 'Playera café', '#6b4a30'))
        self.assertIn('Paleta de neutros y tonos tierra: combina fácil y no cansa.', ev['aciertos'])

    def test_acierto_un_solo_estampado(self):
        ev = self.evaluar(*self.completo(), _prenda('camisa', 'Camisa a cuadros', estampado='cuadros'))
        self.assertTrue(any(a.startswith('Solo Camisa a cuadros tiene estampado (cuadros)') for a in ev['aciertos']))

    def test_acierto_formalidad_parecida_y_su_ausencia(self):
        ev = self.evaluar(*self.completo(), _prenda('playera', 'Playera blanca'))
        self.assertTrue(any('formalidad parecido' in a for a in ev['aciertos']))
        ev = self.evaluar(_prenda('pantalon', 'P'), _prenda('calzado', 'Derby', formalidad='smart'),
                          _prenda('sudadera', 'Hoodie', formalidad='deportivo'))
        self.assertFalse(any('formalidad parecido' in a for a in ev['aciertos']))

    def test_acierto_buen_contraste_con_el_pantalon(self):
        ev = self.evaluar(*self.completo(), _prenda('playera', 'Playera blanca', '#f2f2f2'))
        self.assertIn('Hay buen contraste entre Playera blanca y Pantalón negro.', ev['aciertos'])
        ev = self.evaluar(*self.completo(), _prenda('playera', 'Playera gris', '#2a2a2a'))
        self.assertFalse(any('contraste' in a for a in ev['aciertos']))

    def test_no_hay_mas_de_cuatro_aciertos_ni_sin_colores_falla(self):
        ev = self.evaluar(*self.completo(), _prenda('camisa', 'Camisa a cuadros', '#f2f2f2', estampado='cuadros'),
                          _prenda('sudadera', 'Hoodie rojo', '#d01c28'))
        self.assertLessEqual(len(ev['aciertos']), 4)
        self.assertEqual(self.evaluar(_prenda('playera', 'Sin color'))['aciertos'], [])

    def test_los_avisos_y_las_sugerencias_usan_la_misma_nota(self):
        elegidas = [_prenda('sudadera', 'Hoodie gris', '#808080', formalidad='deportivo')]
        r = self.js("sugerirPrendas(D.e, D.c, 'calzado')[0].puntaje", e=elegidas,
                    c=[_prenda('calzado', 'Derby negros', '#1a1a1a', formalidad='smart')])
        self.assertEqual(r, self.js('puntajeDeAvisos(1, 0)'))