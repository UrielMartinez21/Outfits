from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_http_methods, require_POST

from .forms import OutfitForm, PrendaForm, PrendaImagenForm, slug_de
from .models import CATEGORIAS_UNICAS, Categoria, Clima, Ocasion, Outfit, Prenda


def index(request):
    catalogo = {
        'cats': [
            {'id': c.value, 'label': c.label, 'single': c in CATEGORIAS_UNICAS}
            for c in Categoria
        ],
        'items': [
            {'id': p.slug, 'cat': p.categoria, 'name': p.nombre, 'img': p.url_imagen}
            for p in Prenda.objects.all()
        ],
        'guardar_url': reverse('probador:guardar_outfit'),
    }
    return render(request, 'probador/index.html', {
        'catalogo': catalogo,
        'ocasiones': Ocasion.choices,
        'climas': Clima.choices,
    })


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
    ocasion = request.GET.get('ocasion', '')
    clima = request.GET.get('clima', '')
    if ocasion not in Ocasion.values:
        ocasion = ''
    if clima not in Clima.values:
        clima = ''
    lista = Outfit.objects.prefetch_related('prendas')
    if ocasion:
        lista = lista.filter(ocasion=ocasion)
    if clima:
        lista = lista.filter(clima=clima)
    return render(request, 'probador/outfits.html', {
        'outfits': lista,
        'ocasiones': Ocasion.choices,
        'climas': Clima.choices,
        'ocasion': ocasion,
        'clima': clima,
    })


@require_POST
def eliminar_outfit(request, pk):
    outfit = get_object_or_404(Outfit, pk=pk)
    outfit.imagen.delete(save=False)  # borra también el archivo de media/
    outfit.delete()
    # Conserva los filtros activos al volver a la galería.
    destino = reverse('probador:outfits')
    filtros = {k: v for k in ('ocasion', 'clima') if (v := request.POST.get(k))}
    if filtros:
        destino += '?' + urlencode(filtros)
    return redirect(destino)

def prendas(request):
    todas = list(Prenda.objects.all())
    grupos = [
        (c.label, [p for p in todas if p.categoria == c.value])
        for c in Categoria
    ]
    return render(request, 'probador/prendas.html', {
        'grupos': [(etiqueta, lista) for etiqueta, lista in grupos if lista],
        'total': len(todas),
    })


@require_http_methods(['GET', 'POST'])
def editar_prenda(request, slug):
    prenda = get_object_or_404(Prenda, slug=slug)
    if request.method == 'GET':
        editar = {'nombre': prenda.nombre, 'url': prenda.url_imagen, 'volver': reverse('probador:prendas')}
        return render(request, 'probador/agregar.html', {
            'categorias': Categoria.choices,
            'prenda': prenda,
            'editar': editar,
        })
    form = PrendaImagenForm(request.POST, request.FILES)
    if not form.is_valid():
        errores = ' '.join(e for lista in form.errors.values() for e in lista)
        return JsonResponse({'ok': False, 'error': errores}, status=400)
    prenda.imagen.delete(save=False)  # evita que el almacenamiento renombre el archivo nuevo
    prenda.imagen = form.cleaned_data['imagen']
    prenda.save()
    messages.success(request, f'Se guardaron los cambios de «{prenda.nombre}».')
    return JsonResponse({'ok': True, 'slug': prenda.slug, 'url': prenda.url_imagen})


@require_POST
def eliminar_prenda(request, slug):
    prenda = get_object_or_404(Prenda, slug=slug)
    prenda.imagen.delete(save=False)  # borra también el archivo de media/
    prenda.delete()
    return redirect('probador:prendas')