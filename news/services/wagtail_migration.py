import html
import re
from urllib.parse import urlparse

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from wagtail.models import Page, Site
from wagtail.models import GroupPagePermission

from news.models_wagtail import ArticlePage


def _insert_podcast_player_after_audio_heading(body, audio_url):
    parsed_url = urlparse(audio_url)
    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
        or re.search(r"<audio\b", body, re.IGNORECASE)
    ):
        return body

    block_pattern = re.compile(
        r"<(?P<tag>h[1-6]|p)\b[^>]*>(?P<contents>.*?)</(?P=tag)\s*>",
        re.IGNORECASE | re.DOTALL,
    )
    audio_markup = (
        f'<audio controls preload="none" src="{html.escape(audio_url, quote=True)}">'
        f'<a href="{html.escape(audio_url, quote=True)}">Download audio</a></audio>'
    )

    matches = list(block_pattern.finditer(body))
    for match in reversed(matches):
        text = re.sub(r"<[^>]*>", "", match.group("contents"))
        text = re.sub(r"\s+", " ", html.unescape(text)).strip().casefold()
        if text in {"audio", "audio:"}:
            return f"{body[:match.end()]}{audio_markup}{body[match.end():]}"
    return body


def sync_article_to_wagtail(article):
    page = ArticlePage.objects.filter(wordpress_id=article.wordpress_id).first()
    mapped = ArticlePage.from_article(article)
    if article.is_podcast_episode and article.podcast_audio_url:
        mapped.body = _insert_podcast_player_after_audio_heading(
            mapped.body, article.podcast_audio_url
        )
    site_root = Site.objects.get(is_default_site=True).root_page

    if page is None:
        page = site_root.add_child(instance=mapped)
    else:
        if page.get_parent().pk != site_root.pk:
            page.move(site_root, pos="last-child")
            page.refresh_from_db()
        for field in (
            "title",
            "slug",
            "body",
            "byline",
            "wordpress_url",
            "published_at",
            "featured_image_url",
            "is_podcast_episode",
            "podcast_guid",
            "podcast_audio_url",
            "podcast_audio_length",
            "podcast_duration",
        ):
            if (
                field == "podcast_guid"
                and not getattr(mapped, field)
                and page.podcast_guid
            ):
                continue
            setattr(page, field, getattr(mapped, field))

    revision = page.save_revision()
    if article.published_at:
        revision.publish()
        page.refresh_from_db()
    return page


def sync_live_game_blog_editor_permissions():
    root_page = Page.get_first_root_node()
    access_admin = Permission.objects.get(
        content_type__app_label="wagtailadmin",
        codename="access_admin",
    )
    add_page = Permission.objects.get(
        content_type__app_label="wagtailcore",
        codename="add_page",
    )
    editor_groups = Group.objects.filter(
        permissions__content_type__app_label="live_game_blog",
        permissions__codename="add_blogentry",
    ).distinct()

    direct_permission_users = get_user_model().objects.filter(
        is_active=True,
        is_superuser=False,
        user_permissions__content_type__app_label="live_game_blog",
        user_permissions__codename="add_blogentry",
    ).distinct()

    granted_group_ids = set(editor_groups.values_list("pk", flat=True))
    for group in editor_groups:
        group.permissions.add(access_admin)
        GroupPagePermission.objects.get_or_create(
            group=group,
            page=root_page,
            permission=add_page,
        )

    if direct_permission_users.exists():
        news_editors, _ = Group.objects.get_or_create(name="News Editors")
        granted_group_ids.add(news_editors.pk)
        news_editors.permissions.add(access_admin)
        GroupPagePermission.objects.get_or_create(
            group=news_editors,
            page=root_page,
            permission=add_page,
        )
        for user in direct_permission_users:
            user.groups.add(news_editors)

    return len(granted_group_ids)
