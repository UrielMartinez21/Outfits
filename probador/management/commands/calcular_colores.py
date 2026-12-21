"""Calcula los colores dominantes de las prendas.

Por defecto solo las que aún no los tienen; con --todas, recalcula todas
(útil si se ajusta el algoritmo de probador/colores.py).
"""
from django.core.management.base import BaseCommand

from probador.colores import colores_dominantes
from probador.models import Prenda


class Command(BaseCommand):
    help = 'Calcula los colores dominantes de las fotos de las prendas.'

    def add_arguments(self, parser):
        parser.add_argument('--todas', action='store_true', help='Recalcula también las que ya tienen colores.')

    def handle(self, *args, todas=False, **options):
        prendas = Prenda.objects.all() if todas else Prenda.objects.filter(colores=[])
        hechas = fallidas = 0
        for p in prendas:
            colores = colores_dominantes(p.imagen)
            if p.imagen:
                p.imagen.close()
            if not colores:
                fallidas += 1
                self.stderr.write(f'  No se pudo leer la foto de «{p.nombre}» ({p.imagen.name}).')
                continue
            # update() evita tocar la fecha de modificación (y con ella la caché de la foto).
            Prenda.objects.filter(pk=p.pk).update(colores=colores)
            hechas += 1
            self.stdout.write(f'  {p.nombre}: ' + ' '.join(c['hex'] for c in colores))
        self.stdout.write(self.style.SUCCESS(f'Listo: {hechas} prendas con colores, {fallidas} sin poder leer.'))
