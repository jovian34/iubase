from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("news", "0003_article_categories_published_at_category"),
    ]

    operations = [
        migrations.AddField(
            model_name="article",
            name="byline",
            field=models.CharField(blank=True, max_length=255),
        ),
    ]
