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
- El identificador de una prenda es el nombre en minúsculas con guiones bajos (`Camisa blanca lisa` -> `camisa_blanca_lisa`). Las reglas de `avisos.js` usan esos identificadores.
- Para añadir una regla de combinación, agrega un `if (...) w.push('texto')` en `calcularAvisos` (`static/js/probador/avisos.js`).
- Variables de entorno opcionales: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` (`0` para desactivar), `DJANGO_ALLOWED_HOSTS` (separados por coma).
- Las vistas no piden inicio de sesión: cualquiera que alcance el servidor puede subir prendas. Está pensado para uso local.