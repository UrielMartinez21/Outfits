from django import forms
from django.utils.text import slugify

from .models import Outfit, Prenda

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
