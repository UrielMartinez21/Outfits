from django import forms
from django.utils.text import slugify

from .models import Clima, Ocasion, Outfit, Prenda

MAX_BYTES = 10 * 1024 * 1024


def slug_de(nombre):
    """'Camisa blanca lisa' -> 'camisa_blanca_lisa' (mismo estilo que las fotos existentes)."""
    return slugify(nombre).replace('-', '_')


class PrendaForm(forms.ModelForm):
    class Meta:
        model = Prenda
        fields = ['nombre', 'categoria', 'imagen']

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
    imagen = forms.ImageField()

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