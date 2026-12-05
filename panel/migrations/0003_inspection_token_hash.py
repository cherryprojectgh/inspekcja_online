from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("panel", "0002_merge_completed_statuses")]

    operations = [
        migrations.AddField(
            model_name="inspection",
            name="token_hash",
            field=models.CharField(editable=False, max_length=64, null=True, unique=True),
        ),
    ]
