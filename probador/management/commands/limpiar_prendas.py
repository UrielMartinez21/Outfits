"""
Quita el fondo y mejora las fotos de las prendas ya guardadas.

Aplica el mismo proceso que la pantalla "Agregar prenda":
  1. Recorte del fondo (modelo de segmentación en lugar del lazo manual),
     con "reducir borde 1" y "suavizar borde 1".
  2. "Mejorar": niveles, gamma, contraste, saturación, aclarar sombras y nitidez
     (misma matemática que static/js/probador/agregar.js).
  3. Recortar al contorno de la prenda (con 3 % de margen) y guardar como PNG transparente.

Por defecto solo genera vistas previas en media/_preview/. Con --aplicar guarda
las originales en media/prendas_originales/ y reemplaza las fotos en la base.
"""
import math
import shutil
from pathlib import Path

import numpy as np
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from PIL import Image, ImageOps
from scipy import ndimage

from probador.models import Prenda, ruta_imagen

# Parámetros de "Mejorar" (los mismos que usa el editor).
CONTRASTE, SATURACION, NITIDEZ, SOMBRAS = 6, 10, 30, 25
ERODE, FEATHER = 1, 1


def quitar_fondo(img, session):
    """Devuelve la máscara (uint8 0-255) de la prenda."""
    from rembg import remove

    mask = np.array(remove(img, session=session, only_mask=True))
    # Conserva el objeto principal (y piezas grandes, p. ej. el segundo zapato).
    etiquetas, n = ndimage.label(mask > 128)
    if n > 1:
        areas = ndimage.sum(np.ones_like(mask), etiquetas, range(1, n + 1))
        conservar = [i + 1 for i, a in enumerate(areas) if a >= 0.10 * areas.max()]
        mask = np.where(np.isin(etiquetas, conservar), mask, 0).astype(np.uint8)
    # Rellena huecos pequeños dentro de la prenda.
    rellena = ndimage.binary_fill_holes(mask > 128)
    mask = np.where(rellena & (mask <= 128), 255, mask).astype(np.uint8)
    return mask


def borde(mask):
    """Reducir borde (mínimo en cruz) y suavizar (desenfoque de caja), como en el editor."""
    cruz = ndimage.generate_binary_structure(2, 1)
    for _ in range(ERODE):
        mask = ndimage.minimum_filter(mask, footprint=cruz, mode='nearest')
    if FEATHER:
        mask = ndimage.uniform_filter(mask.astype(np.float32), size=2 * FEATHER + 1, mode='nearest')
        mask = np.rint(mask).astype(np.uint8)
    return mask


def mejorar(rgb, mask):
    """Réplica de improve() y render() de agregar.js. rgb: uint8 (h, w, 3)."""
    lum = np.rint(0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(int)
    frente = mask >= 200
    usar = frente.any() and (mask < 200).any()
    muestra = lum[frente] if usar else lum.ravel()
    if muestra.size == 0:
        muestra = lum.ravel()
    hist = np.bincount(muestra, minlength=256)
    n, total = muestra.size, muestra.sum()
    umbral = n * 0.01
    acc = np.cumsum(hist)
    lo = int(np.argmax(acc >= umbral))
    acc_inv = np.cumsum(hist[::-1])
    hi = 255 - int(np.argmax(acc_inv >= umbral))
    if hi - lo < 70:
        lo, hi = 0, 255
    media = total / n
    mn = min(0.95, max(0.05, (media - lo) / max(1, hi - lo)))
    gamma = min(1.0, max(0.7, math.log(0.5) / math.log(mn)))

    lv = 255 / max(1, hi - lo)
    cc = CONTRASTE * 2.55
    cf = (259 * (cc + 255)) / (255 * (259 - cc))
    v = np.arange(256, dtype=np.float64)
    x = np.clip((v - lo) * lv, 0, 255)
    x = 255 * np.power(x / 255, gamma)
    lut = cf * (x - 128) + 128

    c = lut[rgb]  # (h, w, 3) float
    sh = SOMBRAS / 100
    L = np.clip(0.299 * c[..., 0] + 0.587 * c[..., 1] + 0.114 * c[..., 2], 0, 255)
    c = c + (sh * (1 - L / 255) ** 2 * 70)[..., None]
    gr = (0.299 * c[..., 0] + 0.587 * c[..., 1] + 0.114 * c[..., 2])[..., None]
    c = gr + (c - gr) * (1 + SATURACION / 100)
    c = np.rint(np.clip(c, 0, 255))

    amt = NITIDEZ / 100 * 1.2
    if amt > 0:
        bl = ndimage.uniform_filter(c, size=(3, 3, 1), mode='nearest')
        s = c + amt * (c - bl)
        s[0, :], s[-1, :], s[:, 0], s[:, -1] = c[0, :], c[-1, :], c[:, 0], c[:, -1]  # el editor no toca el borde
        c = np.rint(np.clip(s, 0, 255))
    return c.astype(np.uint8)


def recortar(rgba):
    a = rgba[..., 3]
    ys, xs = np.where(a > 20)
    if xs.size == 0:
        return rgba
    pad = round(max(xs.max() - xs.min(), ys.max() - ys.min()) * 0.03)
    h, w = a.shape
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    x1, y1 = min(w, xs.max() + pad + 1), min(h, ys.max() + pad + 1)
    return rgba[y0:y1, x0:x1]


def procesar(ruta, session):
    img = ImageOps.exif_transpose(Image.open(ruta)).convert('RGB')
    mask = borde(quitar_fondo(img, session))
    rgb = mejorar(np.array(img), mask)
    rgba = np.dstack([rgb, mask])
    return Image.fromarray(recortar(rgba), 'RGBA')


class Command(BaseCommand):
    help = 'Quita el fondo y mejora las fotos de las prendas (vista previa o aplicar).'

    def add_arguments(self, parser):
        parser.add_argument('--aplicar', action='store_true',
                            help='Reemplaza las fotos (guarda las originales en media/prendas_originales/).')
        parser.add_argument('--solo', nargs='+', metavar='SLUG', help='Procesa solo estas prendas.')
        parser.add_argument('--modelo', default='isnet-general-use',
                            help='Modelo de rembg (isnet-general-use, u2net, ...).')

    def handle(self, *args, **opts):
        try:
            from rembg import new_session
        except ImportError:
            raise CommandError('Falta rembg: pip install "rembg[cpu]"')

        prendas = Prenda.objects.all()
        if opts['solo']:
            prendas = prendas.filter(slug__in=opts['solo'])
        if not prendas:
            raise CommandError('No hay prendas que procesar.')

        media = Path(settings.MEDIA_ROOT)
        previo = media / '_preview'
        originales = media / 'prendas_originales'
        self.stdout.write(f'Cargando modelo {opts["modelo"]} (la primera vez se descarga)...')
        session = new_session(opts['modelo'])

        for p in prendas:
            origen = originales / p.imagen.name.removeprefix('prendas/') if opts['aplicar'] else None
            ruta = Path(p.imagen.path)
            if opts['aplicar'] and origen.exists():
                ruta = origen  # ya hay original guardada: se procesa siempre desde ella
            try:
                resultado = procesar(ruta, session)
            except Exception as e:  # noqa: BLE001 - seguir con las demás
                self.stderr.write(f'  ERROR {p.slug}: {e}')
                continue

            if not opts['aplicar']:
                destino = previo / f'{p.slug}.png'
                destino.parent.mkdir(parents=True, exist_ok=True)
                resultado.save(destino, optimize=True)
                self.stdout.write(f'  vista previa: {destino.relative_to(media)}')
                continue

            # Aplicar: respalda la original y reemplaza.
            if not origen.exists():
                origen.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p.imagen.path, origen)
            vieja = Path(p.imagen.path)
            p.imagen.name = ruta_imagen(p, 'x.png')
            nueva = Path(p.imagen.path)
            nueva.parent.mkdir(parents=True, exist_ok=True)
            resultado.save(nueva, optimize=True)
            p.save(update_fields=['imagen'])
            if vieja != nueva and vieja.exists():
                vieja.unlink()
            self.stdout.write(f'  aplicada: {p.imagen.name} ({nueva.stat().st_size // 1024} KB)')

        self.stdout.write(self.style.SUCCESS('Listo.'))
