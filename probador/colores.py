"""Colores dominantes de las fotos de prendas y paleta de un outfit."""
import colorsys

from PIL import Image, ImageOps

# Distancia RGB por debajo de la cual dos colores se consideran el mismo en la paleta.
DISTANCIA_MISMO_COLOR = 40


def _rebobinar(archivo):
    # En un FieldFile, solo consultar .seek abre el archivo y puede fallar si no existe.
    try:
        archivo.seek(0)
    except Exception:
        pass


def colores_dominantes(archivo, cuantos=3):
    """Devuelve [{'hex': '#rrggbb', 'peso': 0.42}, ...] ordenados de más a menos presente.

    Si la foto tiene transparencia (prenda recortada) se usan solo los píxeles de la prenda;
    si no, la zona central, para que el fondo pese menos. Devuelve [] si no se puede leer.
    """
    try:
        _rebobinar(archivo)
        with Image.open(archivo) as im:
            im = ImageOps.exif_transpose(im).convert('RGBA')
            im.thumbnail((120, 120))
    except Exception:
        # Foto que no existe en disco o que no es una imagen.
        return []
    finally:
        # El archivo puede ser una subida que Django aún tiene que guardar.
        _rebobinar(archivo)

    w, h = im.size
    if im.getchannel('A').getextrema()[0] < 250:
        pixeles = [p[:3] for p in im.getdata() if p[3] > 128]
    else:
        centro = im.crop((int(w * .2), int(h * .15), int(w * .8), int(h * .85)))
        pixeles = [p[:3] for p in centro.getdata()]
    if len(pixeles) < 10:
        return []

    muestra = Image.new('RGB', (len(pixeles), 1))
    muestra.putdata(pixeles)
    reducida = muestra.quantize(colors=5, method=Image.Quantize.MEDIANCUT)
    paleta = reducida.getpalette()
    total = len(pixeles)
    resultado = []
    for cuenta, indice in sorted(reducida.getcolors(), reverse=True)[:cuantos]:
        r, g, b = paleta[indice * 3:indice * 3 + 3]
        resultado.append({'hex': f'#{r:02x}{g:02x}{b:02x}', 'peso': round(cuenta / total, 3)})
    return resultado


def _rgb(hex_):
    return tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5))


def _parecidos(a, b):
    return sum((x - y) ** 2 for x, y in zip(_rgb(a), _rgb(b))) ** .5 < DISTANCIA_MISMO_COLOR


def clasificar_color(hex_):
    """Describe un color para las reglas de combinación.
    Devuelve {'hex', 'tono', 'familia', 'fuerte'}. La familia es 'neutro' (negro, blanco, gris,
    marino), 'tierra' (café, beige, camel, crema) o 'color'. 'fuerte' marca los colores vivos
    que llaman la atención y no conviene repetir en un outfit.
    """
    r, g, b = (v / 255 for v in _rgb(hex_))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    h *= 360
    if l < .2 and s < .3:
        tono, familia = 'negro', 'neutro'
    elif l > .8 and s < .25:
        tono, familia = 'blanco', 'neutro'
    elif s < .15:
        tono, familia = 'gris', 'neutro'
    elif 200 <= h < 260 and l < .25:
        tono, familia = 'marino', 'neutro'
    elif 10 <= h < 55 and s < .55:
        tono, familia = 'tierra', 'tierra'
    else:
        familia = 'color'
        if h < 10 or h >= 340:
            tono = 'rojo'
        elif h < 40:
            tono = 'naranja'
        elif h < 70:
            tono = 'amarillo'
        elif h < 170:
            tono = 'verde'
        elif h < 250:
            tono = 'azul'
        elif h < 290:
            tono = 'morado'
        else:
            tono = 'rosa'
    fuerte = familia == 'color' and s >= .4 and .2 <= l <= .7
    return {'hex': hex_, 'tono': tono, 'familia': familia, 'fuerte': fuerte}


# Colores con nombre para que el usuario corrija el color de una prenda sin saber de color.
# Cada uno se clasifica con clasificar_color como indica el nombre (lo comprueban las pruebas).
PALETA_ROPA = [
    ('Negro', '#1c1c1e'), ('Gris oscuro', '#4a4a4d'), ('Gris', '#8e8e93'), ('Blanco', '#f5f5f2'),
    ('Azul marino', '#1b2a4a'), ('Azul rey', '#2f5fd0'), ('Azul claro', '#5b7fa8'), ('Verde', '#2e8b3a'),
    ('Verde olivo', '#5f6b3a'), ('Café', '#6b4a30'), ('Camel', '#b08a5e'), ('Beige', '#d8c8a8'),
    ('Crema', '#eadfc4'), ('Rojo', '#c0242f'), ('Vino', '#74404c'), ('Naranja', '#e07a1f'),
    ('Amarillo', '#e8c52a'), ('Morado', '#6a3fa0'), ('Rosa', '#e58fb0'),
]


def hex_principal(prenda):
    """Color con el que se evalúa la prenda: el que eligió el usuario o, si no, el detectado en la foto."""
    manual = getattr(prenda, 'color_manual', '')
    if manual:
        return manual
    colores = getattr(prenda, 'colores', None)
    return colores[0]['hex'] if colores else None


def paleta_outfit(prendas):
    """Color principal de cada prenda (en el orden recibido), sin repetir colores casi iguales.

    Devuelve [{'hex': '#rrggbb', 'prendas': ['Playera blanca', ...]}, ...].
    """
    paleta = []
    for p in prendas:
        color = hex_principal(p)
        if not color:
            continue
        igual = next((c for c in paleta if _parecidos(c['hex'], color)), None)
        if igual:
            igual['prendas'].append(p.nombre)
        else:
            paleta.append({'hex': color, 'prendas': [p.nombre]})
    return paleta
