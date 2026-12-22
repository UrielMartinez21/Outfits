"""Análisis del armario: qué prendas faltan o sobran para poder combinar bien."""
from collections import Counter

from .models import Abrigo, Categoria, Formalidad

ALTA, MEDIA, BAJA = 'alta', 'media', 'baja'
NIVELES = [(ALTA, 'Te impide armar outfits'), (MEDIA, 'Te limita'), (BAJA, 'Para tener más variedad')]

PARTE_DE_ARRIBA = ('playera', 'camisa', 'sueter', 'sudadera')
NIVEL_FORMAL = {'deportivo': 0, 'casual': 1, 'smart': 2, 'formal': 3}
# Una categoría con tantas prendas, y más de la mitad de la ropa de arriba, desequilibra el armario.
MIN_PRENDAS_REPETIDAS = 5

# Palabras para decir «ningún pantalón» y «una sola sudadera» sin errores de género y número.
NOMBRES = {
    'capa': ('capa', 'capas', 'f'), 'sueter': ('suéter', 'suéteres', 'm'),
    'sudadera': ('sudadera', 'sudaderas', 'f'), 'camisa': ('camisa', 'camisas', 'f'),
    'playera': ('playera', 'playeras', 'f'), 'pantalon': ('pantalón', 'pantalones', 'm'),
    'calzado': ('calzado', 'calzados', 'm'),
}


def _hueco(nivel, titulo, detalle):
    return {'nivel': nivel, 'titulo': titulo, 'detalle': detalle}


def _familia(prenda):
    color = prenda.color_principal
    return color['familia'] if color else None


def analizar_armario(prendas):
    """Recibe las prendas (con categoria, formalidad, estampado, abrigo y color_principal) y devuelve
    {'total', 'por_categoria', 'por_formalidad', 'por_abrigo', 'por_tono', 'huecos'}.
    Cada hueco es {'nivel', 'titulo', 'detalle'}; salen ordenados de lo más grave a lo menos.
    """
    prendas = list(prendas)
    por_cat = Counter(p.categoria for p in prendas)
    resumen = {
        'total': len(prendas),
        'por_categoria': [(c.label, por_cat[c.value]) for c in Categoria],
        'por_formalidad': [(f.label, sum(1 for p in prendas if p.formalidad == f.value)) for f in Formalidad],
        'por_abrigo': [(a.label, sum(1 for p in prendas if p.abrigo == a.value)) for a in Abrigo],
        'por_tono': sorted(Counter(p.color_principal['tono'] for p in prendas if p.color_principal).items(),
                           key=lambda x: (-x[1], x[0])),
        'huecos': [],
    }
    if not prendas:
        resumen['huecos'] = [_hueco(ALTA, 'Tu armario está vacío', 'Agrega tus prendas para ver qué te falta.')]
        return resumen

    huecos = []
    arriba = sum(por_cat[c] for c in PARTE_DE_ARRIBA)

    # --- Lo que impide armar un outfit completo ---
    if not por_cat['pantalon']:
        huecos.append(_hueco(ALTA, 'No tienes pantalones', 'Sin pantalón no se puede armar un outfit completo.'))
    if not por_cat['calzado']:
        huecos.append(_hueco(ALTA, 'No tienes calzado', 'Sin calzado no se puede armar un outfit completo.'))
    if not arriba:
        huecos.append(_hueco(ALTA, 'No tienes ropa para la parte de arriba',
                             'Agrega playeras, camisas, suéteres o sudaderas.'))

    # --- Lo que limita las combinaciones ---
    for cat in ('pantalon', 'calzado'):
        if por_cat[cat] == 1:
            singular = NOMBRES[cat][0]
            huecos.append(_hueco(MEDIA, f'Solo tienes un {singular}',
                                 f'Todos tus outfits llevarán el mismo {singular}: agrega otro para variar.'))
    pantalones = por_cat['pantalon']
    if pantalones and arriba >= 4 * pantalones and arriba >= 6:
        huecos.append(_hueco(MEDIA, 'Muchas prendas de arriba para tan pocos pantalones',
                             f'Tienes {arriba} prendas de arriba y {pantalones} '
                             f'{"pantalón" if pantalones == 1 else "pantalones"}: casi siempre usarás el mismo.'))
    if not any(NIVEL_FORMAL.get(p.formalidad, 1) >= 2 for p in prendas):
        huecos.append(_hueco(MEDIA, 'Nada smart casual ni formal',
                             'Para trabajo, citas o eventos te falta algo más arreglado: una camisa lisa, un pantalón '
                             'de vestir o unos zapatos derby.'))
        arreglado_general = False
    else:
        arreglado_general = True
    if not any(p.abrigo == 'gruesa' for p in prendas):
        huecos.append(_hueco(MEDIA, 'Nada de abrigo para el frío',
                             'No tienes prendas gruesas, como una chaqueta acolchada o un suéter de lana.'))
    if not any(p.abrigo == 'ligera' for p in prendas):
        huecos.append(_hueco(MEDIA, 'Nada ligero para el calor', 'Agrega playeras o camisas ligeras.'))
    for cat in ('pantalon', 'calzado'):
        propias = [p for p in prendas if p.categoria == cat]
        if propias and not any(_familia(p) == 'neutro' for p in propias) and all(p.color_principal for p in propias):
            nombre = NOMBRES[cat][0]
            huecos.append(_hueco(MEDIA, f'Ningún {nombre} de color neutro',
                                 f'Un {nombre} negro, gris o azul marino combina con casi todo.'))

    # --- Variedad ---
    if arreglado_general:
        for cat in ('pantalon', 'calzado'):
            propias = [p for p in prendas if p.categoria == cat]
            if propias and not any(NIVEL_FORMAL.get(p.formalidad, 1) >= 2 for p in propias):
                nombre = NOMBRES[cat][0]
                huecos.append(_hueco(BAJA, f'Ningún {nombre} arreglado',
                                     f'Tienes ropa arreglada, pero ningún {nombre} smart casual o formal que la acompañe.'))
    for cat in PARTE_DE_ARRIBA:
        n = por_cat[cat]
        if n >= MIN_PRENDAS_REPETIDAS and n * 2 > arriba:
            plural = NOMBRES[cat][1]
            huecos.append(_hueco(BAJA, f'Muchas {plural}' if NOMBRES[cat][2] == 'f' else f'Muchos {plural}',
                                 f'{n} de tus {arriba} prendas de arriba son {plural}: '
                                 'agrega otro tipo de prenda para variar.'))
    con_color = [p for p in prendas if p.color_principal]
    tonos = {p.color_principal['tono'] for p in con_color}
    if con_color:
        for tono, texto in (('negro', 'negra'), ('blanco', 'blanca')):
            if tono not in tonos:
                huecos.append(_hueco(BAJA, f'Ninguna prenda {texto}',
                                     f'Una prenda {texto} es un básico que combina con casi todo.'))
    if len(con_color) >= 5 and all(p.color_principal['familia'] != 'color' for p in con_color):
        huecos.append(_hueco(BAJA, 'Todo tu armario es neutro o tierra',
                             'Una prenda de color da vida al outfit; con tantos neutros combinará fácil.'))
    if len(prendas) >= 5 and all(p.estampado == 'liso' for p in prendas):
        huecos.append(_hueco(BAJA, 'Todo es liso', 'Una prenda con rayas o cuadros da variedad si el resto es liso.'))

    orden = {n: i for i, (n, _) in enumerate(NIVELES)}
    resumen['huecos'] = sorted(huecos, key=lambda h: orden[h['nivel']])
    return resumen
