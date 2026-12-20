from django.urls import path

from . import views

app_name = 'probador'

urlpatterns = [
    path('', views.index, name='index'),
    path('agregar/', views.agregar, name='agregar'),
    path('prendas/', views.prendas, name='prendas'),
    path('prendas/<slug:slug>/editar/', views.editar_prenda, name='editar_prenda'),
    path('prendas/<slug:slug>/eliminar/', views.eliminar_prenda, name='eliminar_prenda'),
    path('outfits/', views.outfits, name='outfits'),
    path('outfits/guardar/', views.guardar_outfit, name='guardar_outfit'),
    path('outfits/<int:pk>/eliminar/', views.eliminar_outfit, name='eliminar_outfit'),
]