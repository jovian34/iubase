from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("news", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="article",
            name="wordpress_id",
            field=models.PositiveBigIntegerField(blank=True, null=True, unique=True),
        ),
    ]
