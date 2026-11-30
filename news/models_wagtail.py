import re

from django.db import models
from django.utils.text import slugify
from urllib.parse import unquote
from wagtail.admin.panels import FieldPanel
from wagtail.fields import RichTextField
from wagtail.models import Page


def _normalize_imported_body(body):
    """Make WordPress's unclosed ``br`` tags safe for Wagtail's editor."""
    return re.sub(
        r"<br\b([^>]*)/?>",
        lambda match: f"<br{match.group(1).rstrip().rstrip('/')} />",
        body,
        flags=re.IGNORECASE,
    )



class ArticlePage(Page):
    template = "news/article_page.html"
    body = RichTextField(blank=True)
    byline = models.CharField(max_length=255, blank=True)
    wordpress_id = models.PositiveBigIntegerField(null=True, blank=True, unique=True)
    wordpress_url = models.URLField(max_length=500, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    featured_image_url = models.URLField(max_length=1000, blank=True)
    is_podcast_episode = models.BooleanField(default=False)
    podcast_guid = models.CharField(max_length=500, blank=True)
    podcast_audio_url = models.URLField(max_length=1000, blank=True)
    podcast_audio_length = models.PositiveBigIntegerField(null=True, blank=True)
    podcast_duration = models.CharField(max_length=32, blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("body"),
        FieldPanel("byline"),
        FieldPanel("published_at"),
        FieldPanel("featured_image_url"),
        FieldPanel("is_podcast_episode"),
        FieldPanel("podcast_guid"),
        FieldPanel("podcast_audio_url"),
        FieldPanel("podcast_audio_length"),
        FieldPanel("podcast_duration"),
    ]

    @classmethod
    def from_article(cls, article):
        return cls(
            title=article.title,
            slug=slugify(unquote(article.slug)),
            body=_normalize_imported_body(article.body),
            byline=article.byline,
            wordpress_id=article.wordpress_id,
            wordpress_url=article.wordpress_url,
            published_at=article.published_at,
            featured_image_url=article.featured_image_url,
            is_podcast_episode=article.is_podcast_episode,
            podcast_guid=article.podcast_guid,
            podcast_audio_url=article.podcast_audio_url,
            podcast_audio_length=article.podcast_audio_length,
            podcast_duration=article.podcast_duration,
        )
