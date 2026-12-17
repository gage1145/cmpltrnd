from django.db import migrations, models


def require_empty_region_table(apps, schema_editor):
    region = apps.get_model('catalog', 'Region')
    if region.objects.using(schema_editor.connection.alias).exists():
        raise RuntimeError(
            'Existing Region rows have no ISO alpha-3 codes. Back up the Region-only '
            'SQLite file, then migrate and sync into a fresh file.'
        )


class Migration(migrations.Migration):
    dependencies = [('catalog', '0001_region')]

    operations = [
        migrations.RunPython(require_empty_region_table, migrations.RunPython.noop),
        migrations.RemoveField(model_name='region', name='id'),
        migrations.AlterField(
            model_name='region',
            name='iso2',
            field=models.CharField(max_length=2, primary_key=True, serialize=False, unique=True),
        ),
        migrations.AddField(
            model_name='region',
            name='iso3',
            field=models.CharField(max_length=3, unique=True),
        ),
        migrations.AddField(
            model_name='region',
            name='affiliate_site',
            field=models.CharField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='region',
            name='regional_site',
            field=models.CharField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='region',
            name='event_region',
            field=models.CharField(blank=True, max_length=2, null=True),
        ),
    ]
