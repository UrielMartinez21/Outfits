import re

from django import forms
from django.utils.text import slugify

from .models import Abrigo, Clima, Estampado, Formalidad, Ocasion, Outfit, Prenda

MAX_BYTES = 10 * 1024 * 1024
COLOR_HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
ATRIBUTOS = ('formalidad', 'estampado', 'abrigo')


def _limpiar_color(valor):
    """'' (usar el detectado) o '#rrggbb' en minúsculas."""
    valor = (valor or '').strip()
    if valor and not COLOR_HEX.match(valor):
        raise forms.ValidationError('El color debe tener la forma #rrggbb.')
    return valor.lower()


def slug_de(nombre):
    """'Camisa blanca lisa' -> 'camisa_blanca_lisa' (mismo estilo que las fotos existentes)."""
    return slugify(nombre).replace('-', '_')


class PrendaForm(forms.ModelForm):
    class Meta:
        model = Prenda
        fields = ['nombre', 'categoria', 'imagen', 'formalidad', 'estampado', 'abrigo', 'color_manual']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Si no llegan, la vista usa la sugerencia automática según el nombre y la categoría.
        for campo in ATRIBUTOS:
            self.fields[campo].required = False

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        if not slug_de(nombre):
            raise forms.ValidationError('El nombre debe tener letras o números.')
        return nombre

    def clean_imagen(self):
        imagen = self.cleaned_data['imagen']
        if imagen.size > MAX_BYTES:
            raise forms.ValidationError('La imagen pesa más de 10 MB.')
        return imagen

    def clean_color_manual(self):
        return _limpiar_color(self.cleaned_data.get('color_manual'))


class OutfitForm(forms.ModelForm):
    # Se reciben por slug (p. ej. 'citas'), igual que en los filtros de la galería.
    ocasion = forms.ModelChoiceField(Ocasion.objects.all(), to_field_name='slug', required=False)
    clima = forms.ModelChoiceField(Clima.objects.all(), to_field_name='slug', required=False)

    class Meta:
        model = Outfit
        fields = ['imagen', 'ocasion', 'clima']

    def clean_imagen(self):
        imagen = self.cleaned_data['imagen']
        if imagen.size > MAX_BYTES:
            raise forms.ValidationError('La imagen pesa más de 10 MB.')
        return imagen


class PrendaImagenForm(forms.Form):
    """Cambios al editar una prenda: la foto y, si se manda, el nombre y los datos para combinar."""
    imagen = forms.ImageField()
    nombre = forms.CharField(max_length=120, required=False)
    formalidad = forms.ChoiceField(choices=Formalidad.choices, required=False)
    estampado = forms.ChoiceField(choices=Estampado.choices, required=False)
    abrigo = forms.ChoiceField(choices=Abrigo.choices, required=False)
    color_manual = forms.CharField(required=False)

    def __init__(self, *args, prenda=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.prenda = prenda
        self.slug = None

    def clean_nombre(self):
        """None si no se manda (se conserva el nombre actual). Si cambia, el identificador también."""
        if 'nombre' not in self.data:
            return None
        nombre = self.cleaned_data['nombre'].strip()
        slug = slug_de(nombre)
        if not slug:
            raise forms.ValidationError('El nombre debe tener letras o números.')
        otra = Prenda.objects.filter(slug=slug).exclude(pk=self.prenda.pk if self.prenda else None).first()
        if otra:
            raise forms.ValidationError(f'Ya existe la prenda "{otra.nombre}".')
        self.slug = slug
        return nombre

    def clean_color_manual(self):
        return _limpiar_color(self.cleaned_data.get('color_manual'))

    def clean_imagen(self):
        imagen = self.cleaned_data['imagen']
        if imagen.size > MAX_BYTES:
            raise forms.ValidationError('La imagen pesa más de 10 MB.')
        return imagen

class EtiquetaForm(forms.Form):
    """Crear o renombrar una ocasión o un clima."""
    nombre = forms.CharField(max_length=60)

    def __init__(self, *args, modelo, instancia=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.modelo = modelo
        self.instancia = instancia

    def clean_nombre(self):
        nombre = ' '.join(self.cleaned_data['nombre'].split())
        slug = slugify(nombre)
        if not slug:
            raise forms.ValidationError('El nombre debe tener letras o números.')
        otros = self.modelo.objects.all()
        if self.instancia:
            otros = otros.exclude(pk=self.instancia.pk)
        if otros.filter(nombre__iexact=nombre).exists():
            raise forms.ValidationError(f'Ya existe «{nombre}».')
        # Al crear, el slug no puede repetirse ("Frío" y "frio" darían el mismo).
        if not self.instancia and self.modelo.objects.filter(slug=slug).exists():
            raise forms.ValidationError(f'Ya existe una muy parecida a «{nombre}».')
        self.slug = slug
        return nombre