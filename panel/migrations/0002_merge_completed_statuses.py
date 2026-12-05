from django.db import migrations, models


def merge_completed_statuses(apps, schema_editor):
    Inspection = apps.get_model("panel", "Inspection")
    Inspection.objects.using(schema_editor.connection.alias).filter(
        status__in=("do-eksportu", "wyeksportowana")
    ).update(status="wykonana")


class Migration(migrations.Migration):
    dependencies = [("panel", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="inspection",
            name="status",
            field=models.CharField(
                choices=[
                    ("nowa", "Nowa"),
                    ("w-trakcie", "W trakcie"),
                    ("wygasla", "Link wygasł"),
                    ("wykonana", "Wykonana"),
                ],
                default="nowa",
                max_length=20,
            ),
        ),
        migrations.RunPython(merge_completed_statuses),
    ]
