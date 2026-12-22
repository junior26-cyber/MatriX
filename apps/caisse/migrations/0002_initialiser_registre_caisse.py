from django.db import migrations


def creer_registre(apps, schema_editor):
    apps.get_model("caisse", "RegistreCaisse").objects.using(schema_editor.connection.alias).get_or_create(pk=1)


def supprimer_registre(apps, schema_editor):
    apps.get_model("caisse", "RegistreCaisse").objects.using(schema_editor.connection.alias).filter(pk=1).delete()


class Migration(migrations.Migration):
    dependencies = [("caisse", "0001_initial")]
    operations = [migrations.RunPython(creer_registre, supprimer_registre)]
