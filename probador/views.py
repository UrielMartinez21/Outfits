from datetime import date

from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Max
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.http import require_http_methods, require_POST

from .colores import PALETA_ROPA, paleta_outfit
from .atributos import es_mezclilla, sugerir_atributos
from .huecos import NIVELES, analizar_armario
from .forms import ATRIBUTOS, EtiquetaForm, OutfitForm, PrendaForm, PrendaImagenForm, slug_de
from .models import CATEGORIAS_UNICAS, Abrigo, Categoria, Clima, Estampado, Formalidad, Ocasion, Outfit, Prenda, Uso
from .uso import (
    DIAS_OLVIDADA, DIAS_REPETIDO, dias_sin_usar, hay_historial, rotacion_de_prendas, texto_hace, usos_recientes,
)


def opciones(modelo):
    """Lista [(slug, nombre)] para los selectores de ocasión y clima."""
    return list(modelo.objects.values_list('slug', 'nombre'))


def inicio(request):
    tarjetas = [
        {'url': 'probador:index', 'icono': '👔', 'titulo': 'Probador',
         'texto': 'Arma un outfit con tus prendas y guárdalo.', 'dato': None},
        {'url': 'probador:prendas', 'icono': '🧥', 'titulo': 'Mis prendas',
         'texto': 'Edita o elimina tus prendas.', 'dato': Prenda.objects.count(), 'unidad': 'prenda'},
        {'url': 'probador:outfits', 'icono': '📸', 'titulo': 'Mis outfits',
         'texto': 'Revisa y filtra los outfits guardados.', 'dato': Outfit.objects.count(), 'unidad': 'outfit'},
        {'url': 'probador:etiquetas', 'icono': '🏷️', 'titulo': 'Ocasiones y climas',
         'texto': 'Crea, renombra o elimina las opciones para clasificar outfits.', 'dato': None},
        {'url': 'probador:armario', 'icono': '🧺', 'titulo': 'Mi armario',
         'texto': 'Descubre qué te falta y qué prendas llevas tiempo sin usar.', 'dato': None},
        {'url': 'probador:agregar', 'icono': '＋', 'titulo': 'Agregar prenda',
         'texto': 'Sube la foto de una prenda nueva.', 'dato': None},
    ]
    return render(request, 'probador/inicio.html', {'tarjetas': tarjetas})


def _contexto_probador(outfit=None):
    sin_usar = dias_sin_usar()
    catalogo = {
        'cats': [
            {'id': c.value, 'label': c.label, 'single': c in CATEGORIAS_UNICAS}
            for c in Categoria
        ],
        'items': [
            {
                'id': p.slug, 'cat': p.categoria, 'name': p.nombre, 'img': p.url_imagen,
                # Datos para las reglas de combinación (avisos.js).
                'color': p.color_principal, 'formalidad': p.formalidad, 'estampado': p.estampado,
                'abrigo': p.abrigo, 'denim': es_mezclilla(p.nombre),
                # Días desde que se usó por última vez (None si nunca se registró su uso).
                'sin_usar': sin_usar.get(p.pk),
            }
            for p in Prenda.objects.all()
        ],
        'guardar_url': reverse('probador:guardar_outfit'),
        # Rotación: si ya se registró algún uso y qué outfits se usaron esta semana.
        'historial': hay_historial(),
        'usos_recientes': usos_recientes(),
    }
    if outfit:
        # Modo edición: el probador arranca con las prendas y etiquetas del outfit.
        catalogo['editar'] = {
            'id': outfit.pk,
            'prendas': [p.slug for p in outfit.prendas.all()],
            'ocasion': outfit.ocasion.slug if outfit.ocasion else '',
            'clima': outfit.clima.slug if outfit.clima else '',
            'url': reverse('probador:editar_outfit', args=[outfit.pk]),
            'volver': reverse('probador:outfits'),
        }
    return {
        'catalogo': catalogo,
        'ocasiones': opciones(Ocasion),
        'climas': opciones(Clima),
        'outfit': outfit,
    }


def _opciones_atributos():
    return {
        'formalidades': Formalidad.choices,
        'estampados': Estampado.choices,
        'abrigos': Abrigo.choices,
        'paleta_ropa': PALETA_ROPA,
    }


def index(request):
    return render(request, 'probador/index.html', _contexto_probador())


@require_http_methods(['GET', 'POST'])
def agregar(request):
    if request.method == 'GET':
        return render(request, 'probador/agregar.html', {
            'categorias': Categoria.choices,
            'sugerir_url': reverse('probador:sugerir_atributos'),
            **_opciones_atributos(),
            'actual': sugerir_atributos('', ''),
        })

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
        # Al reemplazar, lo que el usuario no mandó se conserva.
        for campo in ATRIBUTOS:
            if form.cleaned_data[campo]:
                setattr(prenda, campo, form.cleaned_data[campo])
        if 'color_manual' in request.POST:
            prenda.color_manual = form.cleaned_data['color_manual']
    else:
        prenda = form.save(commit=False)
        prenda.slug = slug
        sugeridos = sugerir_atributos(prenda.nombre, prenda.categoria)
        for campo in ATRIBUTOS:
            setattr(prenda, campo, form.cleaned_data[campo] or sugeridos[campo])
    prenda.save()
    return JsonResponse({'ok': True, 'slug': prenda.slug, 'url': prenda.imagen.url})

def _guardar_outfit(form, request):
    """Guarda el outfit y sus prendas juntos: si algo falla, no queda un outfit a medias
    en la base ni su imagen huérfana en media/."""
    try:
        with transaction.atomic():
            outfit = form.save()
            outfit.prendas.set(Prenda.objects.filter(slug__in=request.POST.getlist('prendas')))
    except Exception:
        imagen = form.instance.imagen
        if imagen and imagen.name and form.instance.imagen._committed:
            imagen.storage.delete(imagen.name)
        raise
    return outfit


@require_POST
def guardar_outfit(request):
    form = OutfitForm(request.POST, request.FILES)
    if not form.is_valid():
        errores = ' '.join(e for lista in form.errors.values() for e in lista)
        return JsonResponse({'ok': False, 'error': errores}, status=400)
    outfit = _guardar_outfit(form, request)
    if request.POST.get('desde_edicion') == '1':
        messages.success(request, 'Se guardó como un outfit nuevo; el original no cambió.')
    return JsonResponse({'ok': True, 'id': outfit.pk, 'url': outfit.imagen.url})


@require_http_methods(['GET', 'POST'])
def editar_outfit(request, pk):
    outfit = get_object_or_404(Outfit.objects.select_related('ocasion', 'clima'), pk=pk)
    if request.method == 'GET':
        return render(request, 'probador/index.html', _contexto_probador(outfit))
    anterior = outfit.imagen.name
    form = OutfitForm(request.POST, request.FILES, instance=outfit)
    if not form.is_valid():
        errores = ' '.join(e for lista in form.errors.values() for e in lista)
        return JsonResponse({'ok': False, 'error': errores}, status=400)
    outfit = _guardar_outfit(form, request)
    # La imagen nueva tiene otro nombre; se borra la anterior de media/.
    if anterior and anterior != outfit.imagen.name:
        outfit.imagen.storage.delete(anterior)
    messages.success(request, 'Se guardaron los cambios del outfit.')
    return JsonResponse({'ok': True, 'id': outfit.pk, 'url': outfit.imagen.url})


def outfits(request):
    ocasion = request.GET.get('ocasion', '')
    clima = request.GET.get('clima', '')
    ocasiones, climas = opciones(Ocasion), opciones(Clima)
    # Un valor desconocido se ignora en lugar de vaciar la galería.
    if ocasion not in dict(ocasiones):
        ocasion = ''
    if clima not in dict(climas):
        clima = ''
    lista = Outfit.objects.select_related('ocasion', 'clima').prefetch_related('prendas')
    if ocasion:
        lista = lista.filter(ocasion__slug=ocasion)
    if clima:
        lista = lista.filter(clima__slug=clima)
    # Paleta: color principal de cada prenda, en el orden del lienzo (capas, torso, pantalón, calzado).
    orden = {c.value: i for i, c in enumerate(Categoria)}
    lista = list(lista.annotate(ultimo_uso=Max('usos__fecha'), veces_usado=Count('usos', distinct=True)))
    hoy = timezone.localdate()
    for o in lista:
        if o.ultimo_uso:
            dias = (hoy - o.ultimo_uso).days
            o.uso_texto = texto_hace(dias)
            o.repetido = dias < DIAS_REPETIDO
        # Mismo orden para la paleta y el mosaico de la tarjeta.
        o.prendas_orden = sorted(o.prendas.all(), key=lambda p: orden.get(p.categoria, 99))
        o.paleta = paleta_outfit(o.prendas_orden)
    return render(request, 'probador/outfits.html', {
        'outfits': lista,
        'ocasiones': ocasiones,
        'climas': climas,
        'ocasion': ocasion,
        'clima': clima,
        'hoy': hoy,
        'dias_repetido': DIAS_REPETIDO,
    })


def _galeria_con_filtros(request):
    """Vuelve a la galería conservando los filtros activos."""
    destino = reverse('probador:outfits')
    filtros = {k: v for k in ('ocasion', 'clima') if (v := request.POST.get(k))}
    return destino + '?' + urlencode(filtros) if filtros else destino


@require_POST
def usar_outfit(request, pk):
    """Registra que se usó el outfit hoy o en la fecha indicada (no futura)."""
    outfit = get_object_or_404(Outfit, pk=pk)
    hoy = timezone.localdate()
    texto = request.POST.get('fecha', '').strip()
    try:
        fecha = date.fromisoformat(texto) if texto else hoy
    except ValueError:
        fecha = None
    if fecha is None or fecha > hoy:
        messages.error(request, 'Elige una fecha válida que no sea futura.')
    else:
        _, creado = Uso.objects.get_or_create(outfit=outfit, fecha=fecha)
        if creado:
            messages.success(request, f'Registrado: usaste ese outfit {texto_hace((hoy - fecha).days)}.')
        else:
            messages.info(request, 'Ese día ya estaba registrado para este outfit.')
    return redirect(_galeria_con_filtros(request))


@require_POST
def deshacer_uso_outfit(request, pk):
    """Borra el uso más reciente del outfit (por si se registró por error)."""
    outfit = get_object_or_404(Outfit, pk=pk)
    ultimo = outfit.usos.first()
    if ultimo:
        ultimo.delete()
        messages.success(request, 'Se quitó el último uso de ese outfit.')
    return redirect(_galeria_con_filtros(request))


def armario(request):
    """Huecos del armario y prendas que conviene volver a usar."""
    analisis = analizar_armario(Prenda.objects.all())
    rotacion = rotacion_de_prendas()
    rotacion['olvidadas'] = [(p, d, texto_hace(d)) for p, d in rotacion['olvidadas']]
    grupos = [(titulo, [h for h in analisis['huecos'] if h['nivel'] == nivel]) for nivel, titulo in NIVELES]
    return render(request, 'probador/armario.html', {
        'analisis': analisis,
        'grupos': [(titulo, lista) for titulo, lista in grupos if lista],
        'rotacion': rotacion,
        'dias_olvidada': DIAS_OLVIDADA,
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
            **_opciones_atributos(),
            'actual': {campo: getattr(prenda, campo) for campo in ATRIBUTOS},
            'color_manual': prenda.color_manual,
            'color_detectado': prenda.color_detectado or '',
        })
    form = PrendaImagenForm(request.POST, request.FILES, prenda=prenda)
    if not form.is_valid():
        errores = ' '.join(e for lista in form.errors.values() for e in lista)
        return JsonResponse({'ok': False, 'error': errores}, status=400)
    prenda.imagen.delete(save=False)  # evita que el almacenamiento renombre el archivo nuevo
    if form.cleaned_data['nombre']:
        # El identificador sigue al nombre; la foto nueva se guarda ya con la ruta del identificador nuevo.
        prenda.nombre = form.cleaned_data['nombre']
        prenda.slug = form.slug
    prenda.imagen = form.cleaned_data['imagen']
    for campo in ATRIBUTOS:
        if form.cleaned_data[campo]:
            setattr(prenda, campo, form.cleaned_data[campo])
    if 'color_manual' in request.POST:  # '' vuelve al color detectado
        prenda.color_manual = form.cleaned_data['color_manual']
    prenda.save()
    messages.success(request, f'Se guardaron los cambios de «{prenda.nombre}».')
    return JsonResponse({'ok': True, 'slug': prenda.slug, 'url': prenda.url_imagen})


def sugerir_atributos_prenda(request):
    """Sugerencia de formalidad, estampado y abrigo para el formulario de agregar."""
    categoria = request.GET.get('categoria', '')
    if categoria not in Categoria.values:
        categoria = ''
    return JsonResponse(sugerir_atributos(request.GET.get('nombre', '')[:120], categoria))


@require_POST
def eliminar_prenda(request, slug):
    prenda = get_object_or_404(Prenda, slug=slug)
    prenda.imagen.delete(save=False)  # borra también el archivo de media/
    prenda.delete()
    return redirect('probador:prendas')

# ---------- Ocasiones y climas ----------
TIPOS = {
    'ocasion': (Ocasion, 'la ocasión'),
    'clima': (Clima, 'el clima'),
}


def _tipo(tipo):
    if tipo not in TIPOS:
        raise Http404
    return TIPOS[tipo]


def etiquetas(request):
    secciones = [
        {'tipo': tipo, 'titulo': modelo._meta.verbose_name_plural.capitalize(), 'singular': singular,
         'items': modelo.objects.annotate(usos=Count('outfits'))}
        for tipo, (modelo, singular) in TIPOS.items()
    ]
    return render(request, 'probador/etiquetas.html', {'secciones': secciones})


@require_POST
def crear_etiqueta(request, tipo):
    modelo, singular = _tipo(tipo)
    form = EtiquetaForm(request.POST, modelo=modelo)
    if form.is_valid():
        modelo.objects.create(nombre=form.cleaned_data['nombre'], slug=form.slug)
        messages.success(request, f'Se agregó {singular} «{form.cleaned_data["nombre"]}».')
    else:
        messages.error(request, ' '.join(form.errors['nombre']))
    return redirect('probador:etiquetas')


@require_POST
def editar_etiqueta(request, tipo, pk):
    modelo, _ = _tipo(tipo)
    item = get_object_or_404(modelo, pk=pk)
    form = EtiquetaForm(request.POST, modelo=modelo, instancia=item)
    if form.is_valid():
        anterior = item.nombre
        item.nombre = form.cleaned_data['nombre']
        item.save(update_fields=['nombre'])
        messages.success(request, f'«{anterior}» ahora se llama «{item.nombre}».')
    else:
        messages.error(request, ' '.join(form.errors['nombre']))
    return redirect('probador:etiquetas')


@require_POST
def eliminar_etiqueta(request, tipo, pk):
    modelo, _ = _tipo(tipo)
    item = get_object_or_404(modelo, pk=pk)
    nombre = item.nombre
    item.delete()  # sus outfits quedan sin especificar (SET_NULL)
    messages.success(request, f'Se eliminó «{nombre}».')
    return redirect('probador:etiquetas')