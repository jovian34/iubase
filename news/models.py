from django.db import models


class Article(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=200, unique=True)
    body = models.TextField()
    wordpress_url = models.URLField(max_length=500, unique=True)
    wordpress_id = models.PositiveBigIntegerField(unique=True, null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    byline = models.CharField(max_length=255, blank=True)
    featured_image_url = models.URLField(max_length=1000, blank=True)
    is_podcast_episode = models.BooleanField(default=False)
    podcast_guid = models.CharField(max_length=500, blank=True)
    podcast_audio_url = models.URLField(max_length=1000, blank=True)
    podcast_audio_length = models.PositiveBigIntegerField(null=True, blank=True)
    podcast_duration = models.CharField(max_length=32, blank=True)
    categories = models.ManyToManyField("Category", related_name="articles", blank=True)

    def __str__(self):
        return self.title


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)

    def __str__(self):
        return self.name


from news.models_wagtail import ArticlePage  # noqa: E402,F401
