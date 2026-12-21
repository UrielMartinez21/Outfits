import os
import uuid

from django.db import models
from django.utils import timezone


class Categoria(models.TextChoices):
    CAPA = 'capa', 'Capas / chaquetas'
    SUETER = 'sueter', 'Suéteres'
    SUDADERA = 'sudadera', 'Sudaderas y hoodies'
    CAMISA = 'camisa', 'Camisas'
    PLAYERA = 'playera', 'Playeras'
    PANTALON = 'pantalon', 'Pantalones'
    CALZADO = 'calzado', 'Calzado'


# Carpeta dentro de media/prendas/ para cada categoría.
CARPETAS = {
    Categoria.CAPA: 'chaquetas',
    Categoria.SUETER: 'sueteres',
    Categoria.SUDADERA: 'sudaderas',
    Categoria.CAMISA: 'camisas',
    Categoria.PLAYERA: 'playeras',
    Categoria.PANTALON: 'pantalones',
    Categoria.CALZADO: 'calzado',
}

# Categorías donde solo se puede elegir una prenda a la vez.
CATEGORIAS_UNICAS = {Categoria.PANTALON, Categoria.CALZADO}


def ruta_imagen(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'prendas/{CARPETAS[instance.categoria]}/{instance.slug}{ext}'


class Prenda(models.Model):
    slug = models.SlugField('identificador', max_length=100, unique=True)
    nombre = models.CharField(max_length=120)
    categoria = models.CharField(max_length=20, choices=Categoria.choices)
    imagen = models.ImageField(upload_to=ruta_imagen)
    creada = models.DateTimeField(default=timezone.now, editable=False)
    modificada = models.DateTimeField(default=timezone.now, editable=False)
    # Colores dominantes de la foto: [{'hex': '#1f2a44', 'peso': 0.6}, ...]. Ver colores.py.
    colores = models.JSONField(default=list, blank=True, editable=False)

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    @classmethod
    def from_db(cls, db, field_names, values):
        instancia = super().from_db(db, field_names, values)
        instancia._imagen_cargada = instancia.__dict__.get('imagen')
        return instancia

    def save(self, *args, **kwargs):
        self.modificada = timezone.now()
        # Recalcula los colores solo si la foto cambió (o si nunca se calcularon).
        if self.imagen and (not self.colores or self.imagen.name != getattr(self, '_imagen_cargada', None)):
            from .colores import colores_dominantes
            self.colores = colores_dominantes(self.imagen)
        super().save(*args, **kwargs)
        self._imagen_cargada = self.imagen.name

    @property
    def url_imagen(self):
        # El parámetro v evita que el navegador muestre la foto anterior tras editarla.
        return f'{self.imagen.url}?v={int(self.modificada.timestamp())}'


def ruta_outfit(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'outfits/outfit_{uuid.uuid4().hex[:8]}{ext}'


class Etiqueta(models.Model):
    """Base de Ocasion y Clima. El slug se fija al crear y no cambia al renombrar,
    así los filtros (?ocasion=citas) siguen funcionando."""
    nombre = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=60, unique=True)

    class Meta:
        abstract = True
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Ocasion(Etiqueta):
    class Meta(Etiqueta.Meta):
        verbose_name = 'ocasión'
        verbose_name_plural = 'ocasiones'


class Clima(Etiqueta):
    class Meta(Etiqueta.Meta):
        verbose_name_plural = 'climas'


class Outfit(models.Model):
    imagen = models.ImageField(upload_to=ruta_outfit)
    # Al borrar una ocasión o clima, sus outfits quedan "sin especificar".
    ocasion = models.ForeignKey(Ocasion, null=True, blank=True, on_delete=models.SET_NULL, related_name='outfits')
    clima = models.ForeignKey(Clima, null=True, blank=True, on_delete=models.SET_NULL, related_name='outfits')
    prendas = models.ManyToManyField(Prenda, related_name='outfits', blank=True)
    creado = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ['-creado']

    def __str__(self):
        return f'Outfit {self.pk} ({self.creado:%Y-%m-%d %H:%M})'
