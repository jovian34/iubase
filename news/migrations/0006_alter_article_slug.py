from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("news", "0005_article_podcast_fields"),
    ]

    operations = [
        migrations.AlterField(
            model_name="article",
            name="slug",
            field=models.SlugField(max_length=200, unique=True),
        ),
    ]
