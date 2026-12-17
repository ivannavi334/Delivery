from django.db import migrations


def seed_parcel_types(apps, schema_editor):
    parcel_type = apps.get_model("parcels", "ParcelType")
    for name in ("одежда", "электроника", "разное"):
        parcel_type.objects.using(schema_editor.connection.alias).get_or_create(
            name=name
        )


class Migration(migrations.Migration):
    dependencies = [("parcels", "0001_initial")]
    operations = [migrations.RunPython(seed_parcel_types, migrations.RunPython.noop)]
