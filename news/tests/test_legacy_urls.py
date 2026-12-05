import pytest
from django.urls import reverse

from index import models as index_models
from news.models import Article


@pytest.mark.django_db
def test_news_index_lists_published_articles_newest_first(client):
    older = Article.objects.create(
        title="Older published article",
        slug="older-published-article",
        body="Older body",
        wordpress_url="https://iubase.com/older-published-article/",
        published_at="2024-04-01T12:00:00-04:00",
    )
    newer = Article.objects.create(
        title="Newer published article",
        slug="newer-published-article",
        body="Newer body",
        wordpress_url="https://iubase.com/newer-published-article/",
        published_at="2024-05-01T12:00:00-04:00",
    )

    response = client.get(reverse("news:index"))

    assert response.status_code == 200
    content = response.content.decode()
    assert content.index(newer.title) < content.index(older.title)
    assert index_models.TrafficCounter.objects.filter(page="News Index").exists()


@pytest.mark.django_db
def test_news_index_renders_featured_images(client):
    Article.objects.create(
        title="Article with a news thumbnail",
        slug="article-with-a-news-thumbnail",
        body="Article body",
        wordpress_url="https://iubase.com/article-with-a-news-thumbnail/",
        published_at="2026-11-01T12:00:00-04:00",
        featured_image_url="https://cdn.example/news-thumbnail.jpg",
    )

    response = client.get(reverse("news:index"))

    assert response.status_code == 200
    assert (
        '<img class="news-index-image" '
        'src="https://cdn.example/news-thumbnail.jpg" '
        'alt="Article with a news thumbnail">'
    ).encode() in response.content


@pytest.mark.django_db
def test_news_index_links_to_percent_encoded_wordpress_slug(client):
    Article.objects.create(
        title="A post with encoded punctuation",
        slug="hoosier-baseball-in-the-news-%e2%80%a2-1-24-19",
        body="Article body",
        wordpress_url="https://iubase.com/hoosier-baseball-in-the-news-%e2%80%a2-1-24-19/",
        published_at="2019-01-24T12:00:00-05:00",
    )

    response = client.get(reverse("news:index"))

    assert response.status_code == 200
    assert b"hoosier-baseball-in-the-news-%e2%80%a2-1-24-19" in response.content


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
    assert index_models.TrafficCounter.objects.filter(page=article.title).exists()


@pytest.mark.django_db
def test_article_detail_renders_featured_image(client):
    Article.objects.create(
        title="Article with featured image",
        slug="article-with-featured-image",
        body="Article body",
        wordpress_url="https://iubase.com/article-with-featured-image/",
        featured_image_url="https://cdn.example/featured.jpg",
    )

    response = client.get("/article-with-featured-image/")

    assert response.status_code == 200
    assert '<img class="article-featured-image" src="https://cdn.example/featured.jpg"' in response.content.decode()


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
    assert index_models.TrafficCounter.objects.exists()


@pytest.mark.django_db
def test_legacy_wordpress_about_page_id_redirects_to_about(client):
    response = client.get("/?page_id=22")

    assert response.status_code == 301
    assert response["Location"] == "/about/"
    assert index_models.TrafficCounter.objects.exists()


@pytest.mark.parametrize("legacy_url", ["/standings/", "/?page_id=19"])
@pytest.mark.django_db
def test_legacy_wordpress_standings_urls_redirect_to_conference_app(client, legacy_url):
    response = client.get(legacy_url)

    assert response.status_code == 301
    assert response["Location"] == "/conference/index/"
    assert index_models.TrafficCounter.objects.exists()
