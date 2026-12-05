from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("panel", "0005_photo_storage_key")]

    operations = [
        migrations.AddField(
            model_name="inspection", name="link_seed",
            field=models.CharField(max_length=43, null=True, editable=False),
        ),
    ]
