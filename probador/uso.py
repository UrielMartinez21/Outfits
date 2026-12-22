"""Rotación: cuándo se usó cada outfit y cada prenda."""
from datetime import timedelta

from django.db.models import Max
from django.utils import timezone

from .models import Prenda, Uso

# Un outfit usado hace menos de estos días se considera «repetido».
DIAS_REPETIDO = 7
# Una prenda usada por última vez hace estos días o más se considera olvidada.
DIAS_OLVIDADA = 60


def texto_hace(dias):
    """0 -> 'hoy', 1 -> 'ayer', 5 -> 'hace 5 días', 75 -> 'hace 2 meses', 400 -> 'hace más de un año'."""
    if dias <= 0:
        return 'hoy'
    if dias == 1:
        return 'ayer'
    if dias < 60:
        return f'hace {dias} días'
    if dias < 365:
        return f'hace {dias // 30} meses'
    return 'hace más de un año'


def ultimo_uso_por_prenda():
    """{pk de la prenda: fecha de su último uso}. Solo incluye las que alguna vez se usaron."""
    filas = (Uso.objects.filter(outfit__prendas__isnull=False)
             .values('outfit__prendas').annotate(ultimo=Max('fecha')))
    return {f['outfit__prendas']: f['ultimo'] for f in filas}


def dias_sin_usar(hoy=None):
    """{pk de la prenda: días desde su último uso}. Las prendas nunca usadas no aparecen."""
    hoy = hoy or timezone.localdate()
    return {pk: (hoy - fecha).days for pk, fecha in ultimo_uso_por_prenda().items()}


def hay_historial():
    return Uso.objects.exists()


def usos_recientes(hoy=None):
    """Outfits usados en la última semana: [{'prendas': [slug, ...], 'dias': n}], para avisar si se repiten."""
    hoy = hoy or timezone.localdate()
    desde = hoy - timedelta(days=DIAS_REPETIDO - 1)
    usos = Uso.objects.filter(fecha__gte=desde).select_related('outfit').prefetch_related('outfit__prendas')
    return [
        {'prendas': sorted(p.slug for p in u.outfit.prendas.all()), 'dias': (hoy - u.fecha).days}
        for u in usos if u.outfit.prendas.all()
    ]


def rotacion_de_prendas(hoy=None):
    """Prendas que conviene volver a usar.
    Devuelve {'historial': bool, 'olvidadas': [(prenda, dias)], 'nunca': [prenda]}.
    'olvidadas' va de la más antigua a la más reciente; 'nunca' solo se llena si ya hay historial.
    """
    historial = hay_historial()
    if not historial:
        return {'historial': False, 'olvidadas': [], 'nunca': []}
    dias = dias_sin_usar(hoy)
    olvidadas, nunca = [], []
    for p in Prenda.objects.all():
        if p.pk not in dias:
            nunca.append(p)
        elif dias[p.pk] >= DIAS_OLVIDADA:
            olvidadas.append((p, dias[p.pk]))
    olvidadas.sort(key=lambda x: -x[1])
    return {'historial': True, 'olvidadas': olvidadas, 'nunca': nunca}
