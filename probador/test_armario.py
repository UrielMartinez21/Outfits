"""Pruebas de Mi armario (huecos) y de la rotación de prendas y outfits."""
import json
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import SkipTest

from django.conf import settings
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .colores import clasificar_color
from .huecos import analizar_armario
from .models import Outfit, Prenda, Uso
from .uso import (
    dias_sin_usar, hay_historial, rotacion_de_prendas, texto_hace, ultimo_uso_por_prenda, usos_recientes,
)

JS_DIR = Path(settings.BASE_DIR) / 'static' / 'js' / 'probador'


def P(cat, hex_=None, formalidad='casual', estampado='liso', abrigo='media'):
    """Prenda falsa con lo que necesita analizar_armario (sin base de datos)."""
    return SimpleNamespace(categoria=cat, formalidad=formalidad, estampado=estampado, abrigo=abrigo,
                           color_principal=clasificar_color(hex_) if hex_ else None)


def titulos(analisis, nivel=None):
    return [h['titulo'] for h in analisis['huecos'] if nivel is None or h['nivel'] == nivel]


class HuecosTests(SimpleTestCase):
    def armario_equilibrado(self):
        return [
            P('pantalon', '#1a1a1a'), P('pantalon', '#d8c8a8', formalidad='smart'),
            P('calzado', '#f5f5f2'), P('calzado', '#1a1a1a', formalidad='smart'),
            P('playera', '#f5f5f2', abrigo='ligera'), P('camisa', '#2f5fd0', formalidad='smart', estampado='cuadros'),
            P('sueter', '#8e8e93', abrigo='gruesa'), P('sudadera', '#c0242f'),
        ]

    def test_armario_vacio(self):
        a = analizar_armario([])
        self.assertEqual(a['total'], 0)
        self.assertEqual(titulos(a), ['Tu armario está vacío'])

    def test_armario_equilibrado_no_tiene_huecos(self):
        self.assertEqual(titulos(analizar_armario(self.armario_equilibrado())), [])

    def test_faltan_pantalones_calzado_y_ropa_de_arriba(self):
        a = analizar_armario([P('playera', '#f5f5f2')])
        self.assertEqual(titulos(a, 'alta'), ['No tienes pantalones', 'No tienes calzado'])
        a = analizar_armario([P('pantalon', '#1a1a1a'), P('calzado', '#1a1a1a')])
        self.assertIn('No tienes ropa para la parte de arriba', titulos(a, 'alta'))

    def test_un_solo_pantalon_o_calzado(self):
        prendas = [p for p in self.armario_equilibrado() if p.categoria not in ('pantalon', 'calzado')]
        a = analizar_armario(prendas + [P('pantalon', '#1a1a1a', formalidad='smart'), P('calzado', '#1a1a1a')])
        self.assertIn('Solo tienes un pantalón', titulos(a, 'media'))
        self.assertIn('Solo tienes un calzado', titulos(a, 'media'))

    def test_muchas_prendas_de_arriba_para_un_pantalon(self):
        prendas = [P('pantalon', '#1a1a1a', formalidad='smart'), P('pantalon', '#1a1a1a')]
        prendas += [P('playera', '#f5f5f2', abrigo='ligera') for _ in range(4)] + [P('camisa', '#1a1a1a')] * 3
        self.assertNotIn('Muchas prendas de arriba para tan pocos pantalones', titulos(analizar_armario(prendas)))
        a = analizar_armario(prendas[:1] + prendas[2:])  # 1 pantalón y 7 prendas de arriba
        self.assertIn('Muchas prendas de arriba para tan pocos pantalones', titulos(a, 'media'))

    def test_nada_arreglado(self):
        prendas = [P('pantalon', '#1a1a1a'), P('calzado', '#1a1a1a'), P('playera', '#f5f5f2')]
        self.assertIn('Nada smart casual ni formal', titulos(analizar_armario(prendas), 'media'))
        self.assertNotIn('Nada smart casual ni formal',
                         titulos(analizar_armario(prendas + [P('camisa', '#f5f5f2', formalidad='smart')])))

    def test_calzado_o_pantalon_arreglado_solo_si_ya_hay_ropa_arreglada(self):
        prendas = [P('pantalon', '#1a1a1a'), P('calzado', '#1a1a1a'), P('camisa', '#f5f5f2', formalidad='smart')]
        a = analizar_armario(prendas)
        self.assertIn('Ningún pantalón arreglado', titulos(a, 'baja'))
        self.assertIn('Ningún calzado arreglado', titulos(a, 'baja'))
        self.assertNotIn('Nada smart casual ni formal', titulos(a))

    def test_abrigo_y_ligero(self):
        a = analizar_armario([P('pantalon', '#1a1a1a'), P('calzado', '#1a1a1a'), P('playera', '#f5f5f2')])
        self.assertIn('Nada de abrigo para el frío', titulos(a, 'media'))
        self.assertIn('Nada ligero para el calor', titulos(a, 'media'))

    def test_pantalon_y_calzado_neutros(self):
        prendas = [p for p in self.armario_equilibrado() if p.categoria not in ('pantalon', 'calzado')]
        prendas += [P('pantalon', '#2f5fd0', formalidad='smart'), P('pantalon', '#c0242f'),
                    P('calzado', '#c0242f', formalidad='smart'), P('calzado', '#e8c52a')]
        a = analizar_armario(prendas)
        self.assertIn('Ningún pantalón de color neutro', titulos(a, 'media'))
        self.assertIn('Ningún calzado de color neutro', titulos(a, 'media'))

    def test_sin_colores_no_se_opina_del_color(self):
        prendas = [P('pantalon'), P('calzado'), P('playera'), P('camisa', formalidad='smart')]
        t = titulos(analizar_armario(prendas))
        self.assertFalse(any('neutro' in x or 'negra' in x or 'blanca' in x for x in t))

    def test_demasiadas_de_una_misma_categoria(self):
        prendas = self.armario_equilibrado() + [P('sudadera', '#8e8e93') for _ in range(5)]
        self.assertIn('Muchas sudaderas', titulos(analizar_armario(prendas), 'baja'))
        prendas = self.armario_equilibrado() + [P('sueter', '#8e8e93') for _ in range(6)]
        self.assertIn('Muchos suéteres', titulos(analizar_armario(prendas), 'baja'))

    def test_basicos_negro_y_blanco(self):
        sin_blanco_ni_negro = [P('pantalon', '#8e8e93', formalidad='smart'), P('calzado', '#8e8e93'),
                               P('playera', '#8e8e93', abrigo='ligera'), P('sueter', '#8e8e93', abrigo='gruesa')]
        t = titulos(analizar_armario(sin_blanco_ni_negro), 'baja')
        self.assertIn('Ninguna prenda negra', t)
        self.assertIn('Ninguna prenda blanca', t)

    def test_todo_neutro_y_todo_liso(self):
        prendas = [P('pantalon', '#1a1a1a', formalidad='smart'), P('calzado', '#f5f5f2'), P('playera', '#8e8e93', abrigo='ligera'),
                   P('sueter', '#d8c8a8', abrigo='gruesa'), P('sudadera', '#1a1a1a')]
        t = titulos(analizar_armario(prendas), 'baja')
        self.assertIn('Todo tu armario es neutro o tierra', t)
        self.assertIn('Todo es liso', t)

    def test_los_huecos_salen_de_lo_mas_grave_a_lo_menos(self):
        a = analizar_armario([P('playera', '#8e8e93'), P('sueter', '#8e8e93')])
        orden = [h['nivel'] for h in a['huecos']]
        self.assertEqual(orden, sorted(orden, key=['alta', 'media', 'baja'].index))
        self.assertEqual(orden[0], 'alta')

    def test_resumen_cuenta_por_categoria_formalidad_abrigo_y_tono(self):
        a = analizar_armario(self.armario_equilibrado())
        self.assertEqual(a['total'], 8)
        cats = dict(a['por_categoria'])
        self.assertEqual((cats['Pantalones'], cats['Calzado'], cats['Camisas'], cats['Capas / chaquetas']), (2, 2, 1, 0))
        self.assertEqual(dict(a['por_formalidad'])['Smart casual'], 3)
        self.assertEqual(dict(a['por_abrigo'])['Gruesa'], 1)
        self.assertEqual(dict(a['por_tono'])['negro'], 2)


def crear_prenda(nombre, cat, color=None, **extra):
    return Prenda.objects.create(slug=nombre.lower().replace(' ', '_'), nombre=nombre, categoria=cat,
                                 imagen=f'prendas/{nombre}.jpg', color_manual=color or '', **extra)


def crear_outfit(*prendas, **extra):
    o = Outfit.objects.create(imagen='outfits/x.jpg', **extra)
    o.prendas.set(prendas)
    return o


def hace(dias):
    return timezone.localdate() - timedelta(days=dias)


class TextoHaceTests(SimpleTestCase):
    def test_textos(self):
        casos = {0: 'hoy', 1: 'ayer', 5: 'hace 5 días', 59: 'hace 59 días', 60: 'hace 2 meses', 75: 'hace 2 meses',
                 364: 'hace 12 meses', 400: 'hace más de un año'}
        for dias, texto in casos.items():
            self.assertEqual(texto_hace(dias), texto, dias)


class UsoModeloTests(TestCase):
    def test_un_solo_registro_por_outfit_y_dia(self):
        o = crear_outfit()
        Uso.objects.create(outfit=o, fecha=hace(1))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Uso.objects.create(outfit=o, fecha=hace(1))
        Uso.objects.create(outfit=o, fecha=hace(2))
        self.assertEqual(o.usos.count(), 2)

    def test_la_fecha_por_defecto_es_hoy_y_se_ordena_del_mas_reciente(self):
        o = crear_outfit()
        Uso.objects.create(outfit=o, fecha=hace(3))
        hoy = Uso.objects.create(outfit=o)
        self.assertEqual(hoy.fecha, timezone.localdate())
        self.assertEqual(o.usos.first(), hoy)

    def test_borrar_el_outfit_borra_sus_usos(self):
        o = crear_outfit()
        Uso.objects.create(outfit=o)
        o.delete()
        self.assertFalse(Uso.objects.exists())


class ConsultasDeUsoTests(TestCase):
    def setUp(self):
        self.camisa = crear_prenda('Camisa', 'camisa')
        self.jean = crear_prenda('Jean', 'pantalon')
        self.tenis = crear_prenda('Tenis', 'calzado')

    def test_sin_historial(self):
        self.assertFalse(hay_historial())
        self.assertEqual(ultimo_uso_por_prenda(), {})
        self.assertEqual(rotacion_de_prendas(), {'historial': False, 'olvidadas': [], 'nunca': []})

    def test_ultimo_uso_es_el_mas_reciente_entre_outfits_que_comparten_prenda(self):
        a = crear_outfit(self.camisa, self.jean)
        b = crear_outfit(self.camisa, self.tenis)
        Uso.objects.create(outfit=a, fecha=hace(40))
        Uso.objects.create(outfit=b, fecha=hace(10))
        Uso.objects.create(outfit=a, fecha=hace(80))
        self.assertEqual(ultimo_uso_por_prenda(), {self.camisa.pk: hace(10), self.jean.pk: hace(40), self.tenis.pk: hace(10)})
        self.assertEqual(dias_sin_usar(), {self.camisa.pk: 10, self.jean.pk: 40, self.tenis.pk: 10})

    def test_dias_sin_usar_con_fecha_de_referencia(self):
        Uso.objects.create(outfit=crear_outfit(self.camisa), fecha=hace(3))
        self.assertEqual(dias_sin_usar(hoy=timezone.localdate() + timedelta(days=10)), {self.camisa.pk: 13})

    def test_rotacion_separa_olvidadas_y_nunca_usadas(self):
        Uso.objects.create(outfit=crear_outfit(self.camisa), fecha=hace(90))
        Uso.objects.create(outfit=crear_outfit(self.jean), fecha=hace(59))
        r = rotacion_de_prendas()
        self.assertTrue(r['historial'])
        self.assertEqual([(p.nombre, d) for p, d in r['olvidadas']], [('Camisa', 90)])  # 59 días aún no cuenta
        self.assertEqual([p.nombre for p in r['nunca']], ['Tenis'])

    def test_las_olvidadas_van_de_la_mas_antigua_a_la_mas_reciente(self):
        Uso.objects.create(outfit=crear_outfit(self.camisa), fecha=hace(70))
        Uso.objects.create(outfit=crear_outfit(self.jean), fecha=hace(200))
        self.assertEqual([p.nombre for p, _ in rotacion_de_prendas()['olvidadas']], ['Jean', 'Camisa'])

    def test_outfits_usados_en_la_ultima_semana(self):
        a = crear_outfit(self.jean, self.camisa)
        viejo = crear_outfit(self.tenis)
        vacio = crear_outfit()
        Uso.objects.create(outfit=a, fecha=hace(3))
        Uso.objects.create(outfit=viejo, fecha=hace(7))  # ya pasó la semana
        Uso.objects.create(outfit=vacio, fecha=hace(1))  # sin prendas no se puede comparar
        self.assertEqual(usos_recientes(), [{'prendas': ['camisa', 'jean'], 'dias': 3}])


class UsarOutfitVistaTests(TestCase):
    def setUp(self):
        self.outfit = crear_outfit(crear_prenda('Camisa', 'camisa'))
        self.url = reverse('probador:usar_outfit', args=[self.outfit.pk])

    def test_registra_hoy_y_no_duplica(self):
        r = self.client.post(self.url)
        self.assertRedirects(r, reverse('probador:outfits'))
        self.assertEqual(list(self.outfit.usos.values_list('fecha', flat=True)), [timezone.localdate()])
        r = self.client.post(self.url, follow=True)
        self.assertEqual(self.outfit.usos.count(), 1)
        self.assertContains(r, 'ya estaba registrado')

    def test_registra_una_fecha_pasada(self):
        self.client.post(self.url, {'fecha': hace(5).isoformat()})
        self.assertEqual(self.outfit.usos.get().fecha, hace(5))

    def test_rechaza_fechas_futuras_o_invalidas(self):
        futura = (timezone.localdate() + timedelta(days=1)).isoformat()
        for malo in (futura, 'ayer', '2026-13-45'):
            r = self.client.post(self.url, {'fecha': malo}, follow=True)
            self.assertContains(r, 'fecha válida', msg_prefix=malo)
        self.assertFalse(Uso.objects.exists())

    def test_conserva_los_filtros_al_volver(self):
        r = self.client.post(self.url, {'ocasion': 'citas', 'clima': 'frio'})
        self.assertRedirects(r, reverse('probador:outfits') + '?ocasion=citas&clima=frio', fetch_redirect_response=False)

    def test_solo_post_y_404(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertEqual(self.client.post(reverse('probador:usar_outfit', args=[9999])).status_code, 404)

    def test_deshacer_quita_solo_el_uso_mas_reciente(self):
        Uso.objects.create(outfit=self.outfit, fecha=hace(10))
        Uso.objects.create(outfit=self.outfit, fecha=hace(2))
        url = reverse('probador:deshacer_uso_outfit', args=[self.outfit.pk])
        self.client.post(url)
        self.assertEqual(list(self.outfit.usos.values_list('fecha', flat=True)), [hace(10)])
        self.client.post(url)
        self.assertEqual(self.client.post(url).status_code, 302)  # sin usos no falla
        self.assertEqual(self.client.get(url).status_code, 405)


class GaleriaConUsoTests(TestCase):
    def setUp(self):
        self.outfit = crear_outfit(crear_prenda('Camisa', 'camisa'))

    def galeria(self):
        return self.client.get(reverse('probador:outfits')).content.decode()

    def test_outfit_sin_usar(self):
        html = self.galeria()
        self.assertIn('Sin usar todavía', html)
        self.assertIn('Lo usé hoy', html)
        self.assertNotIn('Deshacer', html)
        self.assertIn(f'max="{timezone.localdate():%Y-%m-%d}"', html)

    def test_outfit_usado_hoy_avisa_que_descanse(self):
        Uso.objects.create(outfit=self.outfit)
        html = self.galeria()
        self.assertIn('Último uso: <b>hoy</b> · 1 vez', html)
        self.assertIn('déjalo descansar', html)
        self.assertIn('Deshacer', html)

    def test_cuenta_las_veces_y_no_avisa_si_pasó_la_semana(self):
        for d in (10, 20, 30):
            Uso.objects.create(outfit=self.outfit, fecha=hace(d))
        html = self.galeria()
        self.assertIn('Último uso: <b>hace 10 días</b> · 3 veces', html)
        self.assertNotIn('déjalo descansar', html)

    def test_el_filtro_se_conserva_en_los_formularios_de_uso(self):
        r = self.client.get(reverse('probador:outfits'))
        self.assertContains(r, 'name="ocasion"', count=1 + 3)  # filtro + 3 formularios (usar, otro día, eliminar) por outfit


class ArmarioVistaTests(TestCase):
    def test_pagina_sin_prendas(self):
        r = self.client.get(reverse('probador:armario'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Tu armario está vacío')
        self.assertContains(r, 'Todavía no registras qué usas')

    def test_muestra_resumen_huecos_y_rotacion(self):
        camisa = crear_prenda('Camisa blanca', 'camisa', color='#f5f5f2')
        jean = crear_prenda('Jean negro', 'pantalon', color='#1a1a1a')
        crear_prenda('Tenis', 'calzado', color='#1a1a1a')
        Uso.objects.create(outfit=crear_outfit(camisa), fecha=hace(90))
        r = self.client.get(reverse('probador:armario'))
        self.assertContains(r, '3 prendas')
        self.assertContains(r, 'Solo tienes un pantalón')
        self.assertContains(r, 'Más de 60 días sin usar')
        self.assertContains(r, 'Último uso: hace 3 meses')
        self.assertContains(r, 'Sin ningún uso registrado')
        self.assertNotContains(r, 'Todavía no registras qué usas')
        self.assertContains(r, jean.nombre)

    def test_menu_e_inicio_incluyen_mi_armario(self):
        url = reverse('probador:armario')
        r = self.client.get(url)
        self.assertContains(r, 'aria-current="page"', count=1)
        self.assertContains(r, f'href="{url}" class="on"')
        self.assertContains(self.client.get(reverse('probador:inicio')), f'href="{url}"')


class CatalogoConRotacionTests(TestCase):
    def test_el_catalogo_trae_dias_sin_usar_historial_y_usos_recientes(self):
        camisa = crear_prenda('Camisa', 'camisa')
        crear_prenda('Jean', 'pantalon')
        c = self.client.get(reverse('probador:index')).context['catalogo']
        self.assertFalse(c['historial'])
        self.assertEqual(c['usos_recientes'], [])
        Uso.objects.create(outfit=crear_outfit(camisa), fecha=hace(4))
        c = self.client.get(reverse('probador:index')).context['catalogo']
        self.assertTrue(c['historial'])
        items = {i['id']: i for i in c['items']}
        self.assertEqual((items['camisa']['sin_usar'], items['jean']['sin_usar']), (4, None))
        self.assertEqual(c['usos_recientes'], [{'prendas': ['camisa'], 'dias': 4}])

    def test_el_probador_carga_rotacion_js_antes_de_app_js(self):
        html = self.client.get(reverse('probador:index')).content.decode()
        self.assertIn('id="recordatorios"', html)
        self.assertLess(html.index('probador/rotacion.js'), html.index('probador/app.js'))


class RotacionJsTests(SimpleTestCase):
    """rotacion.js y el desempate por tiempo sin usar de sugerencias.js, ejecutados con Node."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if not shutil.which('node'):
            raise SkipTest('Node.js no está instalado.')

    def js(self, expresion, **datos):
        archivos = [str(JS_DIR / n) for n in ('avisos.js', 'puntaje.js', 'sugerencias.js', 'rotacion.js')]
        script = (
            "const vm=require('vm'),fs=require('fs');const c={};vm.createContext(c);"
            f"for (const f of {json.dumps(archivos)}) vm.runInContext(fs.readFileSync(f,'utf8'),c);"
            "c.D=JSON.parse(fs.readFileSync(0,'utf8'));"
            f"process.stdout.write(JSON.stringify(vm.runInContext({json.dumps(expresion)},c)));"
        )
        r = subprocess.run([shutil.which('node'), '-e', script], input=json.dumps(datos), capture_output=True,
                           text=True, encoding='utf-8', check=True)
        return json.loads(r.stdout)

    def prenda(self, id_, cat='camisa', sin_usar=None):
        return {'id': id_, 'cat': cat, 'name': id_.capitalize(), 'color': None, 'formalidad': 'casual',
                'estampado': 'liso', 'abrigo': 'media', 'denim': False, 'sin_usar': sin_usar}

    def recordatorios(self, elegidas, usos=(), historial=True):
        return self.js('recordatoriosDeRotacion(D.e, D.u, D.h)', e=elegidas, u=list(usos), h=historial)

    def test_texto_hace(self):
        for dias, texto in {0: 'hoy', 1: 'ayer', 5: 'hace 5 días', 75: 'hace 2 meses', 400: 'hace más de un año'}.items():
            self.assertEqual(self.js(f'textoHace({dias})'), texto)
            self.assertEqual(texto_hace(dias), texto)  # el servidor y el navegador dicen lo mismo

    def test_avisa_si_se_repite_el_mismo_outfit(self):
        elegidas = [self.prenda('camisa'), self.prenda('jean', 'pantalon')]
        r = self.recordatorios(elegidas, [{'prendas': ['jean', 'camisa'], 'dias': 3}])
        self.assertEqual([x['tipo'] for x in r], ['repetido'])
        self.assertIn('lo usaste hace 3 días', r[0]['texto'])

    def test_usa_el_uso_mas_reciente_si_hay_varios(self):
        elegidas = [self.prenda('camisa')]
        r = self.recordatorios(elegidas, [{'prendas': ['camisa'], 'dias': 5}, {'prendas': ['camisa'], 'dias': 1}])
        self.assertIn('lo usaste ayer', r[0]['texto'])

    def test_un_outfit_distinto_no_cuenta_como_repetido(self):
        elegidas = [self.prenda('camisa'), self.prenda('jean', 'pantalon')]
        for usado in (['camisa'], ['camisa', 'jean', 'tenis'], ['camisa', 'otro']):
            self.assertEqual(self.recordatorios(elegidas, [{'prendas': usado, 'dias': 2}]), [])

    def test_recuerda_las_prendas_olvidadas(self):
        elegidas = [self.prenda('camisa', sin_usar=75), self.prenda('jean', 'pantalon', sin_usar=20),
                    self.prenda('tenis', 'calzado', sin_usar=None)]
        r = self.recordatorios(elegidas)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]['tipo'], 'olvidada')
        self.assertIn('Camisa: la usaste por última vez hace 2 meses', r[0]['texto'])

    def test_sin_historial_no_se_recuerda_nada_de_prendas(self):
        self.assertEqual(self.recordatorios([self.prenda('camisa', sin_usar=200)], historial=False), [])

    def test_sin_prendas_elegidas_no_hay_recordatorios(self):
        self.assertEqual(self.recordatorios([], [{'prendas': [], 'dias': 1}]), [])

    def test_maximo_tres_recordatorios_de_prendas_los_mas_olvidados_primero(self):
        elegidas = [self.prenda(f'p{i}', sin_usar=100 + i) for i in range(5)]
        r = self.recordatorios(elegidas)
        self.assertEqual(len(r), 3)
        self.assertTrue(r[0]['texto'].startswith('P4'))

    def test_esolvidada_en_el_limite(self):
        self.assertTrue(self.js('esOlvidada(D.i, true)', i=self.prenda('a', sin_usar=60)))
        self.assertFalse(self.js('esOlvidada(D.i, true)', i=self.prenda('a', sin_usar=59)))
        self.assertFalse(self.js('esOlvidada(D.i, true)', i=self.prenda('a', sin_usar=None)))
        self.assertFalse(self.js('esOlvidada(D.i, false)', i=self.prenda('a', sin_usar=500)))

    def test_las_sugerencias_empatadas_prefieren_la_prenda_mas_olvidada(self):
        elegidas = [self.prenda('playera', 'playera')]
        catalogo = [self.prenda('jean_a', 'pantalon', sin_usar=5), self.prenda('jean_b', 'pantalon', sin_usar=90),
                    self.prenda('jean_c', 'pantalon', sin_usar=None)]
        r = self.js("sugerirPrendas(D.e, D.c, 'pantalon').map(o => o.item.id)", e=elegidas, c=catalogo)
        self.assertEqual(r, ['jean_b', 'jean_a', 'jean_c'])

    def test_la_rotacion_no_salta_por_encima_de_los_avisos(self):
        elegidas = [dict(self.prenda('hoodie', 'sudadera'), formalidad='deportivo')]
        derby = dict(self.prenda('derby', 'calzado', sin_usar=300), formalidad='smart')
        tenis = dict(self.prenda('tenis', 'calzado', sin_usar=1))
        r = self.js("sugerirPrendas(D.e, D.c, 'calzado').map(o => o.item.id)", e=elegidas, c=[derby, tenis])
        self.assertEqual(r, ['tenis', 'derby'])
