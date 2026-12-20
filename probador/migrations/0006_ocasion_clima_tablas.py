"""Convierte ocasión y clima de opciones fijas a tablas editables.

1. Crea las tablas Ocasion y Clima con los valores que había (mismo slug).
2. Añade las referencias nuevas y copia el valor de texto de cada outfit.
3. Quita los campos de texto y deja las referencias con el nombre original.
"""
import django.db.models.deletion
from django.db import migrations, models

OCASIONES = [('amigos', 'Amigos'), ('citas', 'Citas'), ('trabajo', 'Trabajo')]
CLIMAS = [('calor', 'Calor'), ('templado', 'Templado'), ('frio', 'Frío')]


def crear_y_copiar(apps, schema_editor):
    Ocasion = apps.get_model('probador', 'Ocasion')
    Clima = apps.get_model('probador', 'Clima')
    Outfit = apps.get_model('probador', 'Outfit')
    ocasiones = {s: Ocasion.objects.get_or_create(slug=s, defaults={'nombre': n})[0] for s, n in OCASIONES}
    climas = {s: Clima.objects.get_or_create(slug=s, defaults={'nombre': n})[0] for s, n in CLIMAS}
    for o in Outfit.objects.all():
        o.ocasion_ref = ocasiones.get(o.ocasion)
        o.clima_ref = climas.get(o.clima)
        o.save(update_fields=['ocasion_ref', 'clima_ref'])


def copiar_de_vuelta(apps, schema_editor):
    Outfit = apps.get_model('probador', 'Outfit')
    for o in Outfit.objects.select_related('ocasion_ref', 'clima_ref'):
        o.ocasion = o.ocasion_ref.slug if o.ocasion_ref else ''
        o.clima = o.clima_ref.slug if o.clima_ref else ''
        o.save(update_fields=['ocasion', 'clima'])


class Migration(migrations.Migration):

    dependencies = [
        ('probador', '0005_prenda_modificada'),
    ]

    operations = [
        migrations.CreateModel(
            name='Ocasion',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nombre', models.CharField(max_length=60, unique=True)),
                ('slug', models.SlugField(max_length=60, unique=True)),
            ],
            options={'verbose_name': 'ocasión', 'verbose_name_plural': 'ocasiones', 'ordering': ['nombre'], 'abstract': False},
        ),
        migrations.CreateModel(
            name='Clima',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nombre', models.CharField(max_length=60, unique=True)),
                ('slug', models.SlugField(max_length=60, unique=True)),
            ],
            options={'verbose_name_plural': 'climas', 'ordering': ['nombre'], 'abstract': False},
        ),
        migrations.AddField(
            model_name='outfit',
            name='ocasion_ref',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='probador.ocasion'),
        ),
        migrations.AddField(
            model_name='outfit',
            name='clima_ref',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='probador.clima'),
        ),
        migrations.RunPython(crear_y_copiar, copiar_de_vuelta),
        migrations.RemoveField(model_name='outfit', name='ocasion'),
        migrations.RemoveField(model_name='outfit', name='clima'),
        migrations.RenameField(model_name='outfit', old_name='ocasion_ref', new_name='ocasion'),
        migrations.RenameField(model_name='outfit', old_name='clima_ref', new_name='clima'),
        migrations.AlterField(
            model_name='outfit',
            name='ocasion',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='outfits', to='probador.ocasion'),
        ),
        migrations.AlterField(
            model_name='outfit',
            name='clima',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='outfits', to='probador.clima'),
        ),
    ]
