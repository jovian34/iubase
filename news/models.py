from django.db import models


class Article(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    body = models.TextField()
    wordpress_url = models.URLField(max_length=500, unique=True)
    wordpress_id = models.PositiveBigIntegerField(unique=True, null=True, blank=True)

    def __str__(self):
        return self.title
