from django.urls import path

from . import views

app_name = 'probador'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('probador/', views.index, name='index'),
    path('agregar/', views.agregar, name='agregar'),
    path('prendas/', views.prendas, name='prendas'),
    path('prendas/sugerir/', views.sugerir_atributos_prenda, name='sugerir_atributos'),
    path('prendas/<slug:slug>/editar/', views.editar_prenda, name='editar_prenda'),
    path('prendas/<slug:slug>/eliminar/', views.eliminar_prenda, name='eliminar_prenda'),
    path('outfits/', views.outfits, name='outfits'),
    path('outfits/guardar/', views.guardar_outfit, name='guardar_outfit'),
    path('outfits/<int:pk>/editar/', views.editar_outfit, name='editar_outfit'),
    path('outfits/<int:pk>/eliminar/', views.eliminar_outfit, name='eliminar_outfit'),
    path('outfits/<int:pk>/usar/', views.usar_outfit, name='usar_outfit'),
    path('outfits/<int:pk>/usar/deshacer/', views.deshacer_uso_outfit, name='deshacer_uso_outfit'),
    path('armario/', views.armario, name='armario'),
    path('ocasiones-y-climas/', views.etiquetas, name='etiquetas'),
    path('ocasiones-y-climas/<str:tipo>/crear/', views.crear_etiqueta, name='crear_etiqueta'),
    path('ocasiones-y-climas/<str:tipo>/<int:pk>/editar/', views.editar_etiqueta, name='editar_etiqueta'),
    path('ocasiones-y-climas/<str:tipo>/<int:pk>/eliminar/', views.eliminar_etiqueta, name='eliminar_etiqueta'),
]