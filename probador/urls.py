from django.urls import path

from . import views

app_name = 'probador'

urlpatterns = [
    path('', views.index, name='index'),
    path('agregar/', views.agregar, name='agregar'),
    path('outfits/', views.outfits, name='outfits'),
    path('outfits/guardar/', views.guardar_outfit, name='guardar_outfit'),
    path('outfits/<int:pk>/eliminar/', views.eliminar_outfit, name='eliminar_outfit'),
]