from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Article",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("title", models.CharField(max_length=255)),
                ("slug", models.SlugField(unique=True)),
                ("body", models.TextField()),
                ("wordpress_url", models.URLField(max_length=500, unique=True)),
                (
                    "wordpress_id",
                    models.PositiveBigIntegerField(blank=True, null=True, unique=True),
                ),
            ],
        ),
    ]
