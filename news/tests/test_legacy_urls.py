import pytest
from django.urls import reverse

from news.models import Article


@pytest.mark.django_db
def test_legacy_wordpress_permalink_resolves_to_matching_article(client):
    article = Article.objects.create(
        title="A representative IUBase article",
        slug="representative-iubase-article",
        body="Article body",
        wordpress_url="https://iubase.com/representative-iubase-article/",
    )

    response = client.get("/representative-iubase-article/")

    assert response.status_code == 200
    assert article.title.encode() in response.content
    assert reverse("news:article", kwargs={"slug": article.slug}) == response.request["PATH_INFO"]


@pytest.mark.django_db
def test_legacy_wordpress_post_id_redirects_to_article_slug(client):
    article = Article.objects.create(
        title="A post with a legacy numeric URL",
        slug="post-with-legacy-numeric-url",
        body="Article body",
        wordpress_url="https://iubase.com/?p=1056",
        wordpress_id=1056,
    )

    response = client.get("/?p=1056")

    assert response.status_code == 301
    assert response["Location"] == "/post-with-legacy-numeric-url/"
