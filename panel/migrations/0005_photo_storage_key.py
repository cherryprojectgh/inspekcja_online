from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("panel", "0004_participant_capture")]

    operations = [
        migrations.AlterField(
            model_name="inspectionphoto", name="image", field=models.BinaryField(null=True),
        ),
        migrations.AddField(
            model_name="inspectionphoto", name="storage_key",
            field=models.CharField(max_length=120, null=True, editable=False),
        ),
        migrations.AddConstraint(
            model_name="inspectionphoto",
            constraint=models.CheckConstraint(
                condition=(models.Q(image__isnull=False, storage_key__isnull=True)
                           | models.Q(image__isnull=True, storage_key__isnull=False)),
                name="inspection_photo_single_source",
            ),
        ),
    ]
