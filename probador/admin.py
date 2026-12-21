from django.contrib import admin

from .models import Clima, Ocasion, Outfit, Prenda


@admin.register(Prenda)
class PrendaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'categoria', 'formalidad', 'estampado', 'abrigo', 'creada')
    list_filter = ('categoria', 'formalidad', 'estampado', 'abrigo')
    search_fields = ('nombre', 'slug')
    prepopulated_fields = {'slug': ('nombre',)}

@admin.register(Outfit)
class OutfitAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'ocasion', 'clima', 'creado')
    list_filter = ('ocasion', 'clima')
    filter_horizontal = ('prendas',)


@admin.register(Ocasion, Clima)
class EtiquetaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'slug')
    search_fields = ('nombre',)
