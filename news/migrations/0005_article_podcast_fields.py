from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("news", "0004_article_byline"),
    ]

    operations = [
        migrations.AddField(
            model_name="article",
            name="is_podcast_episode",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="article",
            name="podcast_guid",
            field=models.CharField(blank=True, max_length=500),
        ),
        migrations.AddField(
            model_name="article",
            name="podcast_audio_url",
            field=models.URLField(blank=True, max_length=1000),
        ),
        migrations.AddField(
            model_name="article",
            name="podcast_audio_length",
            field=models.PositiveBigIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="article",
            name="podcast_duration",
            field=models.CharField(blank=True, max_length=32),
        ),
    ]
