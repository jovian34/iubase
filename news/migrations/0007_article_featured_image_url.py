from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("news", "0006_alter_article_slug"),
    ]

    operations = [
        migrations.AddField(
            model_name="article",
            name="featured_image_url",
            field=models.URLField(blank=True, max_length=1000),
        ),
    ]
