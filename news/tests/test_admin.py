import pytest
from django.urls import reverse

from news.models import Article, Category


@pytest.mark.django_db
def test_admin_lists_articles_with_migration_fields(admin_client):
    Article.objects.create(
        title="Imported sample article",
        slug="imported-sample-article",
        body="Article body",
        wordpress_url="https://iubase.com/imported-sample-article/",
        wordpress_id=7001,
        byline="Carl James",
        is_podcast_episode=True,
    )

    response = admin_client.get(reverse("admin:news_article_changelist"))

    assert response.status_code == 200
    assert "Imported sample article" in response.content.decode()
    assert "Carl James" in response.content.decode()


@pytest.mark.django_db
def test_admin_lists_imported_categories(admin_client):
    Category.objects.create(name="Hot Corner", slug="hot-corner")

    response = admin_client.get(reverse("admin:news_category_changelist"))

    assert response.status_code == 200
    assert "Hot Corner" in response.content.decode()
