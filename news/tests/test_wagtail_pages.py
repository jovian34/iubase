import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.utils import timezone
from django.urls import reverse
from wagtail.models import Page

from news.models import Article
from news.models_wagtail import ArticlePage
from news.services.wagtail_migration import (
    sync_article_to_wagtail,
    sync_live_game_blog_editor_permissions,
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
