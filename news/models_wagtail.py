import re
import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils.text import slugify
from urllib.parse import unquote
from wagtail.admin.panels import FieldPanel
from wagtail.documents import get_document_model_string
from wagtail.fields import RichTextField
from wagtail.models import Page


def _normalize_imported_body(body):
    """Make WordPress void tags safe for Wagtail's rich text editor."""
    body = re.sub(
        r"<br\b([^>]*)/?>",
        lambda match: f"<br{match.group(1).rstrip().rstrip('/')} />",
        body,
        flags=re.IGNORECASE,
    )
    return re.sub(
        r"<img\b([^>]*)/?>",
        lambda match: f"<img{match.group(1).rstrip().rstrip('/')} />",
        body,
        flags=re.IGNORECASE,
    )


def _duration_for_document(document):
    """Read an MP3's duration and format it for podcast metadata."""
    from mutagen.mp3 import MP3

    try:
        with document.file.open("rb") as audio_file:
            seconds = max(0, round(MP3(audio_file).info.length))
    except Exception:
        # Duration is helpful metadata, but a damaged file or temporary storage
        # error should not prevent the editor from saving the episode.
        return ""

    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"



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
    podcast_audio_document = models.ForeignKey(
        get_document_model_string(),
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="podcast audio file",
        help_text=(
            "Select or upload an MP3 in Wagtail Documents. Its public URL and "
            "byte length are filled automatically."
        ),
    )
    podcast_audio_url = models.URLField(max_length=1000, blank=True)
    podcast_audio_length = models.PositiveBigIntegerField(null=True, blank=True)
    podcast_duration = models.CharField(max_length=32, blank=True)

    content_panels = Page.content_panels + [
        FieldPanel("body"),
        FieldPanel("byline"),
        FieldPanel("published_at"),
        FieldPanel("featured_image_url"),
        FieldPanel("is_podcast_episode"),
        FieldPanel("podcast_audio_document"),
        FieldPanel("podcast_guid"),
        FieldPanel("podcast_audio_url"),
        FieldPanel("podcast_audio_length"),
        FieldPanel("podcast_duration"),
    ]

    def clean(self):
        super().clean()
        if self.podcast_audio_document_id:
            document = self.podcast_audio_document
            self.podcast_audio_url = document.file.url
            self.podcast_audio_length = (
                document.file_size
                if document.file_size is not None
                else document.file.size
            )
            previous_document_id = None
            previous_duration = ""
            if self.pk:
                previous = (
                    type(self).objects.filter(pk=self.pk)
                    .values_list("podcast_audio_document_id", "podcast_duration")
                    .first()
                )
                if previous:
                    previous_document_id, previous_duration = previous
            document_changed = (
                previous_document_id is not None
                and previous_document_id != self.podcast_audio_document_id
            )
            duration_is_unchanged = self.podcast_duration == previous_duration
            if self.is_podcast_episode and (
                not self.podcast_duration
                or (document_changed and duration_is_unchanged)
            ):
                self.podcast_duration = _duration_for_document(document)
        if self.is_podcast_episode and not self.podcast_guid:
            self.podcast_guid = str(uuid.uuid4())

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        site_url = settings.WAGTAILADMIN_BASE_URL.rstrip("/")
        description = self.search_description or strip_tags(self.body or "")
        context["canonical_url"] = f"{site_url}/{self.slug}/"
        context["meta_description"] = " ".join(description.split())[:200]
        if request.user.is_authenticated and self.permissions_for_user(
            request.user
        ).can_edit():
            context["edit_url"] = reverse(
                "wagtailadmin_pages:edit", args=[self.pk]
            )
        return context

    @property
    def should_render_podcast_player(self):
        return (
            self.is_podcast_episode
            and bool(self.podcast_audio_url)
            and not re.search(r"<audio\b", self.body or "", re.IGNORECASE)
        )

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
