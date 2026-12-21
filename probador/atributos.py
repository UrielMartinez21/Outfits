"""Sugerencia automática de formalidad, estampado y abrigo a partir del nombre y la categoría.
Es solo un punto de partida: el usuario puede cambiar cada valor al subir o editar la prenda.
"""
import re
import unicodedata


def _normalizar(texto):
    sin_acentos = unicodedata.normalize('NFD', texto.lower())
    return ''.join(c for c in sin_acentos if unicodedata.category(c) != 'Mn')


def _tiene(texto, patron):
    return re.search(patron, texto) is not None


def sugerir_formalidad(nombre, categoria):
    n = _normalizar(nombre)
    if categoria == 'calzado':
        if _tiene(n, r'oxford|vestir|charol'):
            return 'formal'
        if _tiene(n, r'derby|mocasin|loafer|brogue|zapato'):
            return 'smart'
        if _tiene(n, r'running|runner|futbol|deportiv'):
            return 'deportivo'
        return 'casual'
    if categoria == 'pantalon':
        if _tiene(n, r'sastre|vestir'):
            return 'formal'
        if _tiene(n, r'jogger|pants|buzo|short|deportiv|licra|legging'):
            return 'deportivo'
        return 'casual'
    if categoria == 'sudadera':
        return 'deportivo'
    if categoria == 'capa':
        if _tiene(n, r'traje|sastre'):
            return 'formal'
        if _tiene(n, r'blazer|saco|gabardina|abrigo largo'):
            return 'smart'
        if _tiene(n, r'cortavientos|nailon|deportiv'):
            return 'deportivo'
        return 'casual'
    if categoria == 'camisa':
        if _tiene(n, r'vestir'):
            return 'formal'
        if _tiene(n, r'cuadros|franela|mezclilla|leñador|lenador'):
            return 'casual'
        return 'smart'
    if categoria == 'playera':
        if _tiene(n, r'\bpolo\b'):
            return 'smart'
        if _tiene(n, r'deportiv|dry'):
            return 'deportivo'
    return 'casual'


def sugerir_estampado(nombre, categoria):
    n = _normalizar(nombre)
    if _tiene(n, r'cuadros|franela|escoces|tartan|vichy'):
        return 'cuadros'
    if _tiene(n, r'rayas|rayado|franjas'):
        return 'rayas'
    if _tiene(n, r'bloques|geometric|color block'):
        return 'bloques'
    if _tiene(n, r'estampad|grafic|logo|dibujo|print'):
        return 'dibujo'
    return 'liso'


def sugerir_abrigo(nombre, categoria):
    n = _normalizar(nombre)
    if categoria in ('playera',):
        return 'ligera'
    if categoria == 'camisa':
        return 'media' if _tiene(n, r'franela') else 'ligera'
    if categoria == 'capa':
        if _tiene(n, r'acolchad|borrego|forro|lana|parka|abrigo'):
            return 'gruesa'
        if _tiene(n, r'cortavientos|impermeable'):
            return 'ligera'
        return 'media'
    if categoria == 'sueter':
        return 'gruesa' if _tiene(n, r'lana|grueso|trenzado') else 'media'
    if categoria == 'pantalon' and _tiene(n, r'short|bermuda'):
        return 'ligera'
    return 'media'


def sugerir_atributos(nombre, categoria):
    """{'formalidad': ..., 'estampado': ..., 'abrigo': ...} con valores válidos del modelo."""
    return {
        'formalidad': sugerir_formalidad(nombre, categoria),
        'estampado': sugerir_estampado(nombre, categoria),
        'abrigo': sugerir_abrigo(nombre, categoria),
    }


def es_mezclilla(nombre):
    return _tiene(_normalizar(nombre), r'mezclilla|denim|\bjeans?\b')
