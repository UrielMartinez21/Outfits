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

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        self.modificada = timezone.now()
        super().save(*args, **kwargs)

    @property
    def url_imagen(self):
        # El parámetro v evita que el navegador muestre la foto anterior tras editarla.
        return f'{self.imagen.url}?v={int(self.modificada.timestamp())}'


def ruta_outfit(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f'outfits/outfit_{uuid.uuid4().hex[:8]}{ext}'


class Ocasion(models.TextChoices):
    AMIGOS = 'amigos', 'Amigos'
    CITAS = 'citas', 'Citas'
    TRABAJO = 'trabajo', 'Trabajo'


class Clima(models.TextChoices):
    CALOR = 'calor', 'Calor'
    TEMPLADO = 'templado', 'Templado'
    FRIO = 'frio', 'Frío'


class Outfit(models.Model):
    imagen = models.ImageField(upload_to=ruta_outfit)
    ocasion = models.CharField(max_length=20, choices=Ocasion.choices, blank=True)
    clima = models.CharField(max_length=20, choices=Clima.choices, blank=True)
    prendas = models.ManyToManyField(Prenda, related_name='outfits', blank=True)
    creado = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ['-creado']

    def __str__(self):
        return f'Outfit {self.pk} ({self.creado:%Y-%m-%d %H:%M})'
