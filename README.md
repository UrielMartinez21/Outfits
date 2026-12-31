# Outfits

Probador de outfits hecho con Django. Eliges prendas, ves el outfit armado, recibes avisos de combinación y puedes guardar la imagen. Las prendas nuevas se suben desde el navegador (con recorte y mejora de la foto).

## Puesta en marcha

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata prendas_iniciales   # carga las 33 prendas existentes
python manage.py runserver
```

- Inicio (tarjetas con cada sección): http://127.0.0.1:8000/
- Probador: http://127.0.0.1:8000/probador/
- Agregar prenda: http://127.0.0.1:8000/agregar/
- Mis prendas (editar o eliminar): http://127.0.0.1:8000/prendas/
- Mis outfits (galería): http://127.0.0.1:8000/outfits/
- Ocasiones y climas: http://127.0.0.1:8000/ocasiones-y-climas/
- Mi armario (huecos y rotación): http://127.0.0.1:8000/armario/
- Administración: http://127.0.0.1:8000/admin/ (crea un usuario con `python manage.py createsuperuser`)

Pruebas: `python manage.py test`

## Estructura

```
manage.py
config/                      Ajustes y URLs del proyecto
probador/                    Aplicación (models, views, forms, urls, admin, tests, fixtures)
templates/
  base.html
  probador/                  index.html (probador), agregar.html
static/
  css/probador/              probador.css, agregar.css
  js/probador/               config.js, avisos.js, render.js, app.js, agregar.js
  images/
media/outfits/             Outfits guardados desde el probador
media/prendas/<carpeta>/     Fotos subidas (chaquetas, sueteres, sudaderas, camisas, playeras, pantalones, calzado)
```

## Notas

- Las fotos viven en `media/` y se sirven en `/media/` mientras `DEBUG` esté activo. Para producción hay que servirlas con el servidor web.
- El identificador de una prenda es el nombre en minúsculas con guiones bajos (`Camisa blanca lisa` -> `camisa_blanca_lisa`). Al editar una prenda se puede cambiar el nombre: el identificador, la dirección de edición y el nombre de la foto cambian con él; los outfits guardados no se afectan. No se permite un nombre que dé el mismo identificador que otra prenda.
- Las reglas de combinación (`static/js/probador/avisos.js`) no nombran prendas: usan el color de la foto (`probador/colores.py`, `clasificar_color`) y tres datos de cada prenda: formalidad, estampado y nivel de abrigo. Al subir una prenda se sugieren según su nombre y categoría (`probador/atributos.py`) y se pueden corregir en el paso 4; también al editarla. Para añadir una regla, agrega un `if (...) w.push('texto')` en `calcularAvisos`. Las pruebas de las reglas ejecutan `avisos.js` con Node.js y se omiten si no está instalado.
- Mi armario (`probador/huecos.py`): resume tus prendas por categoría, formalidad, abrigo y color, y lista lo que te falta o te sobra (sin pantalón o calzado, nada arreglado ni de abrigo, pocos neutros, demasiadas prendas de una categoría...) de lo más grave a lo menos. Los colores salen del color de cada prenda, así que conviene corregirlos.
- Rotación (`probador/uso.py`, `static/js/probador/rotacion.js`): en Mis outfits, «Lo usé hoy» (o «Otro día») registra el uso de un outfit y «Deshacer» quita el último. Con eso el probador avisa si repites el mismo outfit en la semana, marca con un reloj las prendas que llevas 60 días o más sin usar y, a igualdad de avisos, sugiere primero la que más tiempo lleva guardada. Mi armario lista esas prendas y las que nunca se han usado. El uso se borra junto con el outfit.
- Puntaje del outfit (`static/js/probador/puntaje.js`): nota de 0 a 100 que resta 25 puntos por cada aviso de combinación y 10 por cada prenda que falta (pantalón, calzado), con un veredicto y hasta cuatro frases de lo que funciona (neutros que equilibran un color, un solo estampado, formalidad parecida, buen contraste con el pantalón). El puntaje se calcula en el navegador y no se guarda con el outfit.
- «Completa tu outfit» (`static/js/probador/sugerencias.js`): con al menos una prenda elegida, el probador propone pantalón, calzado y una capa opcional. Cada candidata se prueba con las mismas reglas de `avisos.js`; se muestran primero las que añaden menos avisos y, a igual número, las de color más neutro. Al hacer clic se agrega al outfit.
- El color de cada prenda se detecta de la foto, pero las fotos con poca luz o con fondo salen grisáceas y las reglas las toman por neutras. En el paso 4 de Agregar o Editar prenda se puede elegir el color real (colores con nombre u «Otro color»); «Automático» vuelve al detectado. Los colores con nombre están en `PALETA_ROPA` (`probador/colores.py`).
- Variables de entorno opcionales: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` (`0` para desactivar), `DJANGO_ALLOWED_HOSTS` (separados por coma).
- Las vistas no piden inicio de sesión: cualquiera que alcance el servidor puede subir prendas. Está pensado para uso local.