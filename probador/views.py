from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from .forms import OutfitForm, PrendaForm, slug_de
from .models import CATEGORIAS_UNICAS, Categoria, Outfit, Prenda


def index(request):
    catalogo = {
        'cats': [
            {'id': c.value, 'label': c.label, 'single': c in CATEGORIAS_UNICAS}
            for c in Categoria
        ],
        'items': [
            {'id': p.slug, 'cat': p.categoria, 'name': p.nombre, 'img': p.imagen.url}
            for p in Prenda.objects.all()
        ],
        'guardar_url': reverse('probador:guardar_outfit'),
    }
    return render(request, 'probador/index.html', {'catalogo': catalogo})


@require_http_methods(['GET', 'POST'])
def agregar(request):
    if request.method == 'GET':
        return render(request, 'probador/agregar.html', {'categorias': Categoria.choices})

    form = PrendaForm(request.POST, request.FILES)
    if not form.is_valid():
        errores = ' '.join(e for lista in form.errors.values() for e in lista)
        return JsonResponse({'ok': False, 'error': errores}, status=400)

    slug = slug_de(form.cleaned_data['nombre'])
    existente = Prenda.objects.filter(slug=slug).first()
    if existente and request.POST.get('reemplazar') != '1':
        return JsonResponse(
            {'ok': False, 'existe': True, 'error': f'Ya existe la prenda "{existente.nombre}".'},
            status=409,
        )

    if existente:
        existente.imagen.delete(save=False)  # evita que el almacenamiento renombre el archivo nuevo
        prenda = existente
        prenda.nombre = form.cleaned_data['nombre']
        prenda.categoria = form.cleaned_data['categoria']
        prenda.imagen = form.cleaned_data['imagen']
    else:
        prenda = form.save(commit=False)
        prenda.slug = slug
    prenda.save()
    return JsonResponse({'ok': True, 'slug': prenda.slug, 'url': prenda.imagen.url})

@require_POST
def guardar_outfit(request):
    form = OutfitForm(request.POST, request.FILES)
    if not form.is_valid():
        errores = ' '.join(e for lista in form.errors.values() for e in lista)
        return JsonResponse({'ok': False, 'error': errores}, status=400)
    outfit = form.save()
    outfit.prendas.set(Prenda.objects.filter(slug__in=request.POST.getlist('prendas')))
    return JsonResponse({'ok': True, 'id': outfit.pk, 'url': outfit.imagen.url})


def outfits(request):
    lista = Outfit.objects.prefetch_related('prendas')
    return render(request, 'probador/outfits.html', {'outfits': lista})
