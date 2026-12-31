import os
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.utils import timezone
from django.urls import reverse
from wagtail.embeds.embeds import get_finder_for_embed
from wagtail.embeds.finders import get_finders
from wagtail.images import get_image_model
from wagtail.models import Collection, GroupPagePermission, Page, Site

from index import models as index_models
from news.models import Article
from news.models_wagtail import ArticlePage
from news.services.wagtail_migration import (
    sync_article_to_wagtail,
    sync_live_game_blog_editor_permissions,
)


def test_wagtail_embed_finders_accept_flickr_youtube_and_x_urls():
    finders = get_finders()

    assert any(finder.accept("https://flic.kr/p/2r3Vv24") for finder in finders)
    assert any(
        finder.accept("https://www.youtube.com/watch?v=abc123_XYz0")
        for finder in finders
    )
    assert any(
        finder.accept("https://x.com/iubase/status/1234567890")
        for finder in finders
    )


def test_wagtail_flickr_short_link_requests_use_iubase_user_agent():
    response = Mock()
    response.json.return_value = {
        "type": "photo",
        "url": "https://live.staticflickr.com/photo.jpg",
    }
    url = "https://flic.kr/p/2sJf1W5"

    with patch("requests.get", return_value=response) as request:
        get_finder_for_embed(url)

    assert request.call_args.kwargs["headers"] == {
        "User-agent": "IUBase/1.0 (+https://iubase.com)"
    }


@pytest.mark.django_db
def test_public_article_shows_new_tab_edit_link_only_to_page_editors(client):
    article = Article.objects.create(
        title="Article with a permission-aware edit link",
        slug="article-with-permission-aware-edit-link",
        body="Article body",
        wordpress_url="https://iubase.com/article-with-permission-aware-edit-link/",
        wordpress_id=8090,
        published_at=timezone.now(),
    )
    page = sync_article_to_wagtail(article)
    edit_url = reverse("wagtailadmin_pages:edit", args=[page.pk])

    response = client.get(f"/{page.slug}/")
    assert response.status_code == 200
    assert edit_url.encode() not in response.content

    unauthorized_user = get_user_model().objects.create_user(
        username="news-reader",
        email="reader@example.com",
        password="password",
    )
    client.force_login(unauthorized_user)
    response = client.get(f"/{page.slug}/")
    assert edit_url.encode() not in response.content

    editor = get_user_model().objects.create_user(
        username="news-page-editor",
        email="editor@example.com",
        password="password",
    )
    editor_group = Group.objects.create(name="Article Page Editors")
    editor.groups.add(editor_group)
    change_page = Permission.objects.get(
        content_type__app_label="wagtailcore",
        codename="change_page",
    )
    site_root = Page.objects.get(pk=Site.objects.get(is_default_site=True).root_page_id)
    GroupPagePermission.objects.create(
        group=editor_group,
        page=site_root,
        permission=change_page,
    )

    client.force_login(editor)
    response = client.get(f"/{page.slug}/")

    assert response.status_code == 200
    assert (
        f'<a class="edit-button admin-terminal-button" href="{edit_url}" target="_blank" '
        'rel="noopener">Edit Article</a>'
    ).encode() in response.content


@pytest.mark.django_db
def test_internal_wagtail_page_link_uses_the_target_page_url(client):
    site = Site.objects.get(is_default_site=True)
    root_page = Page.objects.get(pk=site.root_page_id)
    target_page = root_page.add_child(
        instance=ArticlePage(
            title="Internal link target",
            slug="internal-link-target",
            body="Target page body",
        )
    )
    target_page.save_revision().publish()
    source_page = root_page.add_child(
        instance=ArticlePage(
            title="Internal link source",
            slug="internal-link-source",
            body=(
                '<p><a linktype="page" id="'
                f'{target_page.pk}'
                '">Read the related article</a></p>'
            ),
        )
    )
    source_page.save_revision().publish()

    response = client.get(f"/{source_page.slug}/")

    assert response.status_code == 200
    assert (
        f'<a href="/{target_page.slug}/">Read the related article</a>'.encode()
        in response.content
    )


@pytest.mark.django_db
def test_wagtail_article_page_can_represent_an_imported_article():
    article = Article.objects.create(
        title="Imported Wagtail article",
        slug="imported-wagtail-article",
        body="<p>Preserved article content</p>",
        wordpress_url="https://iubase.com/imported-wagtail-article/",
        wordpress_id=8001,
        published_at=timezone.now(),
        byline="Carl James",
        featured_image_url="https://cdn.example/featured.jpg",
    )

    page = ArticlePage.from_article(article)

    assert isinstance(page, Page)
    assert page.title == article.title
    assert page.slug == article.slug
    assert page.body == article.body
    assert page.wordpress_id == article.wordpress_id
    assert page.wordpress_url == article.wordpress_url
    assert page.byline == article.byline
    assert page.featured_image_url == article.featured_image_url


@pytest.mark.django_db
def test_sync_imported_article_into_wagtail_tree_is_repeatable():
    article = Article.objects.create(
        title="Published legacy article",
        slug="published-legacy-article",
        body="<p>Legacy body</p>",
        wordpress_url="https://iubase.com/published-legacy-article/",
        wordpress_id=8002,
        published_at=timezone.now(),
        byline="Carl James",
    )

    first_page = sync_article_to_wagtail(article)
    second_page = sync_article_to_wagtail(article)

    assert first_page.pk == second_page.pk
    assert second_page.live is True
    assert second_page.wordpress_id == 8002
    assert second_page.wordpress_url == article.wordpress_url
    assert ArticlePage.objects.filter(wordpress_id=8002).count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    "audio_heading",
    ["<h3>Audio:</h3>", "<p><strong>Audio:&nbsp;</strong></p>"],
)
def test_sync_inserts_podcast_player_after_audio_heading(audio_heading):
    audio_url = "https://cdn.example/new-episode.mp3"
    article = Article.objects.create(
        title="New podcast episode",
        slug="new-podcast-episode",
        body=f"<p>Episode notes.</p>{audio_heading}",
        wordpress_url="https://iubase.com/new-podcast-episode/",
        wordpress_id=8020,
        published_at=timezone.now(),
        is_podcast_episode=True,
        podcast_audio_url=audio_url,
    )

    page = sync_article_to_wagtail(article)

    expected_player = (
        f'<audio controls preload="none" src="{audio_url}">'
        f'<a href="{audio_url}">Download audio</a></audio>'
    )
    assert page.body == f"<p>Episode notes.</p>{audio_heading}{expected_player}"


@pytest.mark.django_db
def test_sync_does_not_insert_podcast_player_for_non_episode_with_audio_heading():
    article = Article.objects.create(
        title="Article with an audio heading",
        slug="article-with-audio-heading",
        body="<p>Audio:</p>",
        wordpress_url="https://iubase.com/article-with-audio-heading/",
        wordpress_id=8021,
        published_at=timezone.now(),
        podcast_audio_url="https://cdn.example/other-audio.mp3",
    )

    page = sync_article_to_wagtail(article)

    assert page.body == article.body


@pytest.mark.django_db
def test_sync_keeps_generated_podcast_guid_when_legacy_article_has_no_guid():
    article = Article.objects.create(
        title="Podcast episode without an imported GUID",
        slug="podcast-episode-without-imported-guid",
        body="<p>Episode notes</p>",
        wordpress_url="https://iubase.com/podcast-episode-without-imported-guid/",
        wordpress_id=8023,
        published_at=timezone.now(),
        is_podcast_episode=True,
        podcast_audio_url="https://cdn.example/episode-without-guid.mp3",
    )

    first_sync = sync_article_to_wagtail(article)
    first_guid = first_sync.podcast_guid
    second_sync = sync_article_to_wagtail(article)

    assert first_guid
    assert second_sync.podcast_guid == first_guid


@pytest.mark.django_db
def test_sync_places_new_articles_under_the_default_wagtail_site_root():
    article = Article.objects.create(
        title="Article under the site root",
        slug="article-under-site-root",
        body="Article body",
        wordpress_url="https://iubase.com/article-under-site-root/",
        wordpress_id=8010,
        published_at=timezone.now(),
    )

    page = sync_article_to_wagtail(article)

    site = Site.objects.get(is_default_site=True)
    assert page.get_parent().pk == site.root_page_id


@pytest.mark.django_db
def test_sync_moves_existing_articles_under_the_default_wagtail_site_root():
    article = Article.objects.create(
        title="Previously misplaced article",
        slug="previously-misplaced-article",
        body="Article body",
        wordpress_url="https://iubase.com/previously-misplaced-article/",
        wordpress_id=8011,
        published_at=timezone.now(),
    )
    misplaced_page = Page.get_first_root_node().add_child(
        instance=ArticlePage(
            title=article.title,
            slug=article.slug,
            wordpress_id=article.wordpress_id,
        )
    )

    page = sync_article_to_wagtail(article)

    site = Site.objects.get(is_default_site=True)
    assert page.pk == misplaced_page.pk
    assert page.get_parent().pk == site.root_page_id


@pytest.mark.django_db
def test_wagtail_sync_normalizes_percent_encoded_legacy_slug():
    legacy_slug = "hoosier-baseball-in-the-news-%e2%80%a2-1-24-19"
    article = Article.objects.create(
        title="Hoosier Baseball in the News",
        slug=legacy_slug,
        body="Article body",
        wordpress_url=f"https://iubase.com/{legacy_slug}/",
        wordpress_id=8003,
        published_at=timezone.now(),
    )

    page = sync_article_to_wagtail(article)

    assert page.slug == "hoosier-baseball-in-the-news-1-24-19"
    assert page.wordpress_url == article.wordpress_url


def test_wagtail_admin_route_is_exposed(admin_client):
    response = admin_client.get(reverse("wagtailadmin_home"))

    assert response.status_code == 200


def test_wagtail_admin_uses_environment_configured_path(admin_client):
    admin_path = os.getenv("WAGTAIL_ADMIN_WORD", "cms").strip("/")

    response = admin_client.get(f"/{admin_path}/")

    assert response.status_code == 200


@pytest.mark.django_db
def test_unauthenticated_wagtail_admin_access_uses_google_login(client):
    admin_path = os.getenv("WAGTAIL_ADMIN_WORD", "cms").strip("/") or "cms"

    response = client.get(f"/{admin_path}/")

    assert response.status_code == 302
    location = urlsplit(response["Location"])
    assert location.path == "/accounts/google/login/"
    assert parse_qs(location.query).get("next") == [f"/{admin_path}/"]


@pytest.mark.django_db
def test_public_article_route_serves_live_wagtail_page(client):
    article = Article.objects.create(
        title="Public Wagtail article",
        slug="public-wagtail-article",
        body="<p>Legacy body</p>",
        wordpress_url="https://iubase.com/public-wagtail-article/",
        wordpress_id=8004,
        published_at=timezone.now(),
    )
    page = sync_article_to_wagtail(article)
    page.body = "<p>Wagtail body</p>"
    page.save_revision().publish()

    response = client.get("/public-wagtail-article/")

    assert response.status_code == 200
    assert b"Wagtail body" in response.content
    assert index_models.TrafficCounter.objects.filter(page=page.title).exists()


@pytest.mark.django_db
def test_public_article_editor_visit_is_not_logged(client):
    article = Article.objects.create(
        title="Article visited by an editor",
        slug="article-visited-by-an-editor",
        body="Article body",
        wordpress_url="https://iubase.com/article-visited-by-an-editor/",
        wordpress_id=8110,
        published_at=timezone.now(),
    )
    page = sync_article_to_wagtail(article)
    editor = get_user_model().objects.create_user(
        username="traffic-test-editor",
        email="editor@example.com",
        password="password",
    )
    editor_group = Group.objects.create(name="Traffic Test Article Editors")
    editor.groups.add(editor_group)
    change_page = Permission.objects.get(
        content_type__app_label="wagtailcore",
        codename="change_page",
    )
    site_root = Page.objects.get(pk=Site.objects.get(is_default_site=True).root_page_id)
    GroupPagePermission.objects.create(
        group=editor_group,
        page=site_root,
        permission=change_page,
    )
    client.force_login(editor)

    response = client.get(f"/{page.slug}/")

    assert response.status_code == 200
    assert not index_models.TrafficCounter.objects.exists()


@pytest.mark.django_db
def test_public_article_renders_byline_and_date_on_one_line(client):
    article = Article.objects.create(
        title="Article with inline metadata",
        slug="article-with-inline-metadata",
        body="<p>Article body</p>",
        wordpress_url="https://iubase.com/article-with-inline-metadata/",
        wordpress_id=8022,
        published_at=timezone.make_aware(datetime(2026, 3, 25, 12, 0)),
        byline="Carl James",
    )
    page = sync_article_to_wagtail(article)

    response = client.get(f"/{page.slug}/")

    assert response.status_code == 200
    assert (
        '<p class="article-meta">By Carl James '
        '<span aria-hidden="true">•</span> March 25, 2026</p>'
        in response.content.decode()
    )


@pytest.mark.django_db
def test_public_article_includes_canonical_and_social_preview_metadata(client):
    article = Article.objects.create(
        title="A shareable IUBase article",
        slug="shareable-iubase-article",
        body="<p>A clear summary for readers sharing this article.</p>",
        wordpress_url="https://iubase.com/shareable-iubase-article/",
        wordpress_id=8112,
        published_at=timezone.now(),
        featured_image_url="https://cdn.example/shareable-featured.jpg",
    )
    page = sync_article_to_wagtail(article)

    response = client.get(f"/{page.slug}/")
    content = response.content.decode()

    assert response.status_code == 200
    assert '<link rel="canonical" href="https://iubase.com/shareable-iubase-article/">' in content
    assert '<meta property="og:title" content="A shareable IUBase article">' in content
    assert '<meta property="og:type" content="article">' in content
    assert '<meta property="og:url" content="https://iubase.com/shareable-iubase-article/">' in content
    assert '<meta property="og:image" content="https://cdn.example/shareable-featured.jpg">' in content
    assert '<meta name="twitter:card" content="summary_large_image">' in content
    assert '<meta name="description" content="A clear summary for readers sharing this article.">' in content


@pytest.mark.django_db
def test_news_index_lists_articles_created_directly_in_wagtail(client):
    page = Page.get_first_root_node().add_child(
        instance=ArticlePage(
            title="Wagtail authored article",
            slug="wagtail-authored-article",
            body="<p>Written in Wagtail</p>",
            published_at=timezone.now(),
        )
    )
    page.save_revision().publish()

    response = client.get(reverse("news:index"))

    assert response.status_code == 200
    assert b"Wagtail authored article" in response.content
    assert b'href="/wagtail-authored-article/"' in response.content


@pytest.mark.django_db
def test_podcast_news_filter_lists_published_wagtail_episodes_only(client):
    root = Page.get_first_root_node()
    episode = root.add_child(
        instance=ArticlePage(
            title="Wagtail podcast episode",
            slug="wagtail-podcast-episode-filter",
            body="Episode body",
            published_at=timezone.now(),
            is_podcast_episode=True,
        )
    )
    episode.save_revision().publish()
    regular_story = root.add_child(
        instance=ArticlePage(
            title="Wagtail regular story",
            slug="wagtail-regular-story-filter",
            body="Story body",
            published_at=timezone.now(),
        )
    )
    regular_story.save_revision().publish()

    response = client.get("/news/podcasts/")

    assert response.status_code == 200
    assert b"Wagtail podcast episode" in response.content
    assert b"Wagtail regular story" not in response.content


@pytest.mark.django_db
def test_sitemap_lists_public_routes_and_published_articles_but_not_drafts(client):
    article = Article.objects.create(
        title="Sitemap published article",
        slug="sitemap-published-article",
        body="Article body",
        wordpress_url="https://iubase.com/sitemap-published-article/",
        wordpress_id=8111,
        published_at=timezone.now(),
    )
    page = sync_article_to_wagtail(article)
    draft = Page.get_first_root_node().add_child(
        instance=ArticlePage(
            title="Sitemap draft article",
            slug="sitemap-draft-article",
            body="Draft body",
        )
    )

    response = client.get("/sitemap.xml")
    content = response.content.decode()

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/xml")
    assert "https://iubase.com/" in content
    assert "https://iubase.com/news/" in content
    assert "https://iubase.com/news/podcasts/" in content
    assert "https://iubase.com/about/" in content
    assert f"https://iubase.com/{page.slug}/" in content
    assert draft.slug not in content


@pytest.mark.django_db
def test_public_wagtail_article_renders_inline_image_embeds(client):
    image_model = get_image_model()
    image = image_model.objects.create(
        title="Inline article image",
        file="original_images/inline-article-image.jpg",
        width=640,
        height=480,
        collection=Collection.get_first_root_node(),
    )
    rendition = SimpleNamespace(
        img_tag=lambda *args, **kwargs: (
            '<img src="https://cdn.example/inline-rendition.jpg">'
        )
    )
    page = Page.get_first_root_node().get_children().first().add_child(
        instance=ArticlePage(
            title="Article with inline image",
            slug="article-with-inline-image",
            body=(
                f'<p>Before image</p><embed embedtype="image" id="{image.pk}" '
                'alt="Inline article image" format="fullwidth" />'
            ),
            published_at=timezone.now(),
        )
    )
    page.save_revision().publish()

    with patch.object(image_model, "get_rendition", return_value=rendition):
        response = client.get("/article-with-inline-image/")

    assert response.status_code == 200
    assert b'<img src="https://cdn.example/inline-rendition.jpg">' in response.content
    assert b"<embed" not in response.content


@pytest.mark.django_db
def test_wagtail_admin_can_edit_imported_body_with_unclosed_br_tag(admin_client):
    article = Article.objects.create(
        title="Imported article with a line break",
        slug="imported-article-with-line-break",
        body="<p>First line<br>Second line</p><p>Next paragraph</p>",
        wordpress_url="https://iubase.com/imported-article-with-line-break/",
        wordpress_id=8012,
        published_at=timezone.now(),
    )
    page = sync_article_to_wagtail(article)

    admin_path = os.getenv("WAGTAIL_ADMIN_WORD", "cms").strip("/") or "cms"
    response = admin_client.get(f"/{admin_path}/pages/{page.pk}/edit/")

    assert response.status_code == 200
    assert ArticlePage.objects.get(pk=page.pk).body == (
        "<p>First line<br />Second line</p><p>Next paragraph</p>"
    )
    assert article.body == "<p>First line<br>Second line</p><p>Next paragraph</p>"


@pytest.mark.django_db
def test_wagtail_admin_can_edit_imported_body_with_linked_image(admin_client):
    article = Article.objects.create(
        title="Imported article with a linked image",
        slug="imported-article-with-linked-image",
        body=(
            '<p><a href="https://example.com/photo">'
            '<img src="https://cdn.example/photo.jpg" alt="Photo"></a></p>'
        ),
        wordpress_url="https://iubase.com/imported-article-with-linked-image/",
        wordpress_id=8013,
        published_at=timezone.now(),
    )
    page = sync_article_to_wagtail(article)

    admin_path = os.getenv("WAGTAIL_ADMIN_WORD", "cms").strip("/") or "cms"
    response = admin_client.get(f"/{admin_path}/pages/{page.pk}/edit/")

    assert response.status_code == 200


@pytest.mark.django_db
def test_encoded_legacy_article_slug_redirects_to_wagtail_slug(client):
    legacy_slug = "hoosier-baseball-in-the-news-%e2%80%a2-1-24-19"
    article = Article.objects.create(
        title="Hoosier Baseball in the News",
        slug=legacy_slug,
        body="Article body",
        wordpress_url=f"https://iubase.com/{legacy_slug}/",
        wordpress_id=8005,
        published_at=timezone.now(),
    )
    page = sync_article_to_wagtail(article)

    response = client.get(f"/{legacy_slug}/")

    assert response.status_code == 301
    assert response["Location"] == f"/{page.slug}/"


@pytest.mark.django_db
def test_live_game_blog_article_groups_receive_wagtail_draft_access():
    group = Group.objects.create(name="Live Game Contributors")
    permission = Permission.objects.get(
        content_type__app_label="live_game_blog",
        codename="add_blogentry",
    )
    group.permissions.add(permission)

    sync_live_game_blog_editor_permissions()

    assert group.permissions.filter(codename="access_admin").exists()
    root_page = Page.get_first_root_node()
    assert root_page.group_permissions.filter(
        group=group,
        permission__codename="add_page",
    ).exists()
    assert not root_page.group_permissions.filter(
        group=group,
        permission__codename="publish_page",
    ).exists()


@pytest.mark.django_db
def test_users_with_direct_live_game_add_permission_join_news_editors_group():
    user = get_user_model().objects.create_user(
        username="direct-editor",
        email="editor@example.com",
        password="test-password",
    )
    user.user_permissions.add(
        Permission.objects.get(
            content_type__app_label="live_game_blog",
            codename="add_blogentry",
        )
    )

    sync_live_game_blog_editor_permissions()

    news_editors = Group.objects.get(name="News Editors")
    assert user in news_editors.user_set.all()
    assert news_editors.permissions.filter(codename="access_admin").exists()
    assert Page.get_first_root_node().group_permissions.filter(
        group=news_editors,
        permission__codename="add_page",
    ).exists()
