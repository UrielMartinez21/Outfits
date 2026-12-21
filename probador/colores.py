"""Colores dominantes de las fotos de prendas y paleta de un outfit."""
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


def paleta_outfit(prendas):
    """Color principal de cada prenda (en el orden recibido), sin repetir colores casi iguales.

    Devuelve [{'hex': '#rrggbb', 'prendas': ['Playera blanca', ...]}, ...].
    """
    paleta = []
    for p in prendas:
        if not p.colores:
            continue
        color = p.colores[0]['hex']
        igual = next((c for c in paleta if _parecidos(c['hex'], color)), None)
        if igual:
            igual['prendas'].append(p.nombre)
        else:
            paleta.append({'hex': color, 'prendas': [p.nombre]})
    return paleta
