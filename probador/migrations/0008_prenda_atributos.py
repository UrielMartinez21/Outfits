from django.db import migrations, models

from probador.atributos import sugerir_atributos


def sugerir_para_existentes(apps, schema_editor):
    """Las prendas que ya existen reciben la sugerencia automática según su nombre y categoría."""
    Prenda = apps.get_model('probador', 'Prenda')
    for p in Prenda.objects.all():
        for campo, valor in sugerir_atributos(p.nombre, p.categoria).items():
            setattr(p, campo, valor)
        p.save(update_fields=['formalidad', 'estampado', 'abrigo'])


class Migration(migrations.Migration):

    dependencies = [
        ('probador', '0007_prenda_colores'),
    ]

    operations = [
        migrations.AddField(
            model_name='prenda',
            name='formalidad',
            field=models.CharField(
                choices=[('deportivo', 'Deportivo'), ('casual', 'Casual'), ('smart', 'Smart casual'), ('formal', 'Formal')],
                default='casual', max_length=20),
        ),
        migrations.AddField(
            model_name='prenda',
            name='estampado',
            field=models.CharField(
                choices=[('liso', 'Liso'), ('rayas', 'Rayas'), ('cuadros', 'Cuadros'),
                         ('bloques', 'Bloques o geométrico'), ('dibujo', 'Dibujo o logo')],
                default='liso', max_length=20),
        ),
        migrations.AddField(
            model_name='prenda',
            name='abrigo',
            field=models.CharField(
                choices=[('ligera', 'Ligera'), ('media', 'Media'), ('gruesa', 'Gruesa')],
                default='media', max_length=20, verbose_name='nivel de abrigo'),
        ),
        migrations.RunPython(sugerir_para_existentes, migrations.RunPython.noop),
    ]
