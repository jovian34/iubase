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
