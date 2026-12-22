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


class Formalidad(models.TextChoices):
    DEPORTIVO = 'deportivo', 'Deportivo'
    CASUAL = 'casual', 'Casual'
    SMART = 'smart', 'Smart casual'
    FORMAL = 'formal', 'Formal'


class Estampado(models.TextChoices):
    LISO = 'liso', 'Liso'
    RAYAS = 'rayas', 'Rayas'
    CUADROS = 'cuadros', 'Cuadros'
    BLOQUES = 'bloques', 'Bloques o geométrico'
    DIBUJO = 'dibujo', 'Dibujo o logo'


class Abrigo(models.TextChoices):
    LIGERA = 'ligera', 'Ligera'
    MEDIA = 'media', 'Media'
    GRUESA = 'gruesa', 'Gruesa'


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
    # Color elegido por el usuario (#rrggbb). Si está vacío se usa el detectado en la foto.
    color_manual = models.CharField('color de la prenda', max_length=7, blank=True, default='')
    # Datos que usan las reglas de combinación (avisos.js). Se sugieren al subir la prenda.
    formalidad = models.CharField(max_length=20, choices=Formalidad.choices, default=Formalidad.CASUAL)
    estampado = models.CharField(max_length=20, choices=Estampado.choices, default=Estampado.LISO)
    abrigo = models.CharField('nivel de abrigo', max_length=20, choices=Abrigo.choices, default=Abrigo.MEDIA)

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
    def color_principal(self):
        """Clasificación del color dominante ({'tono', 'familia', 'fuerte', 'hex'}) o None."""
        from .colores import clasificar_color, hex_principal
        hex_ = hex_principal(self)
        return clasificar_color(hex_) if hex_ else None

    @property
    def color_detectado(self):
        """Color dominante calculado de la foto (#rrggbb) o None."""
        return self.colores[0]['hex'] if self.colores else None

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

class Uso(models.Model):
    """Un día en que se usó un outfit guardado. De aquí sale cuándo se usó cada prenda por última vez."""
    outfit = models.ForeignKey(Outfit, on_delete=models.CASCADE, related_name='usos')
    fecha = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ['-fecha']
        constraints = [models.UniqueConstraint(fields=['outfit', 'fecha'], name='un_uso_por_outfit_y_dia')]

    def __str__(self):
        return f'{self.outfit} usado el {self.fecha:%Y-%m-%d}'
