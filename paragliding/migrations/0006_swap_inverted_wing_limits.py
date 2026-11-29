from django.db import migrations
from django.db.models import F


def swap_inverted_limits(apps, schema_editor):
    # Dış aktarım min/max değerlerini ters yazmış. Yalnızca ters kayıtlar değişir,
    # bu yüzden tekrar çalışması güvenlidir. UPDATE iki alanda da eski değerleri okur.
    Wing = apps.get_model("paragliding", "Wing")
    Wing.objects.filter(weight_min__gt=F("weight_max")).update(
        weight_min=F("weight_max"), weight_max=F("weight_min")
    )


class Migration(migrations.Migration):
    dependencies = [
        ("paragliding", "0005_harness_reserve"),
    ]

    operations = [
        migrations.RunPython(swap_inverted_limits, migrations.RunPython.noop),
    ]
