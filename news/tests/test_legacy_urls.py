import pytest
from datetime import timedelta
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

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
    assert 'class="news-filter-link is-active" aria-current="page" href="/news/">News</a>' in content
    assert 'class="news-article-grid"' in content
    assert 'class="news-index-main"' in content
    assert b'href="/news/podcasts/">Podcast episodes</a>' in response.content
    assert index_models.TrafficCounter.objects.filter(page="News Index").exists()


@pytest.mark.django_db
def test_news_index_excludes_podcast_episodes(client):
    Article.objects.create(
        title="Podcast should be separate",
        slug="podcast-should-be-separate",
        body="Episode body",
        wordpress_url="https://iubase.com/podcast-should-be-separate/",
        published_at="2026-12-01T12:00:00-05:00",
        is_podcast_episode=True,
    )

    response = client.get("/news/")
    content = response.content.decode()

    assert response.status_code == 200
    assert "Podcast should be separate" not in content
    assert 'aria-current="page" href="/news/">News</a>' in content
    assert "All news</a>" not in content


@pytest.mark.django_db
def test_news_and_podcast_indexes_include_canonical_social_metadata(client):
    index_pages = (
        (
            "/news/",
            "IUBase News",
            "Latest Indiana Hoosiers baseball news and coverage from IUBase.",
        ),
        (
            "/news/podcasts/",
            "Talking Hoosier Baseball",
            "Podcast episodes and postgame media from IUBase.",
        ),
    )

    for path, title, description in index_pages:
        response = client.get(path)
        content = response.content.decode()

        assert response.status_code == 200
        assert f'<link rel="canonical" href="https://iubase.com{path}">' in content
        assert f'<meta property="og:title" content="{title}">' in content
        assert '<meta property="og:type" content="website">' in content
        assert f'<meta name="description" content="{description}">' in content


@pytest.mark.django_db
def test_podcast_news_filter_lists_only_published_podcast_episodes(client):
    episode = Article.objects.create(
        title="Published podcast episode",
        slug="published-podcast-episode",
        body="Episode body",
        wordpress_url="https://iubase.com/published-podcast-episode/",
        published_at="2026-10-01T12:00:00-04:00",
        is_podcast_episode=True,
    )
    Article.objects.create(
        title="Regular news story",
        slug="regular-news-story",
        body="Story body",
        wordpress_url="https://iubase.com/regular-news-story/",
        published_at="2026-10-02T12:00:00-04:00",
    )
    Article.objects.create(
        title="Unpublished podcast episode",
        slug="unpublished-podcast-episode",
        body="Draft body",
        wordpress_url="https://iubase.com/unpublished-podcast-episode/",
        is_podcast_episode=True,
    )

    response = client.get("/news/podcasts/")

    assert response.status_code == 200
    assert b'href="/news/">News</a>' in response.content
    assert b'class="news-filter-link is-active" aria-current="page" href="/news/podcasts/">Podcast episodes</a>' in response.content
    assert episode.title.encode() in response.content
    assert b"Regular news story" not in response.content
    assert b"Unpublished podcast episode" not in response.content
    assert index_models.TrafficCounter.objects.filter(page="Podcast Index").exists()


@pytest.mark.django_db
def test_news_index_paginates_published_articles(client):
    for index in range(21):
        Article.objects.create(
            title=f"Paginated news article {index:02d}",
            slug=f"paginated-news-article-{index:02d}",
            body="Article body",
            wordpress_url=f"https://iubase.com/paginated-news-article-{index:02d}/",
            published_at=timezone.now() - timedelta(days=index),
        )

    first_page = client.get("/news/")

    assert first_page.status_code == 200
    assert b"Paginated news article 00" in first_page.content
    assert b"Paginated news article 19" in first_page.content
    assert b"Paginated news article 20" not in first_page.content
    assert b'href="/news/?page=2"' in first_page.content

    second_page = client.get("/news/?page=2")

    assert second_page.status_code == 200
    assert b"Paginated news article 20" in second_page.content
    assert b'href="/news/"' in second_page.content


@pytest.mark.django_db
def test_news_index_filters_by_year_and_month(client):
    september = Article.objects.create(
        title="September report",
        slug="september-report",
        body="September body",
        wordpress_url="https://iubase.com/september-report/",
        published_at="2026-09-12T12:00:00-04:00",
    )
    october = Article.objects.create(
        title="October report",
        slug="october-report",
        body="October body",
        wordpress_url="https://iubase.com/october-report/",
        published_at="2026-10-12T12:00:00-04:00",
    )

    response = client.get("/news/?year=2026&month=9")
    content = response.content.decode()

    assert response.status_code == 200
    assert september.title in content
    assert october.title not in content


@pytest.mark.django_db
def test_news_index_filters_by_year_without_month(client):
    Article.objects.create(
        title="Older report",
        slug="older-report-filter-year",
        body="Older body",
        wordpress_url="https://iubase.com/older-report-filter-year/",
        published_at="2025-09-12T12:00:00-04:00",
    )
    current = Article.objects.create(
        title="Current year report",
        slug="current-year-report",
        body="Current body",
        wordpress_url="https://iubase.com/current-year-report/",
        published_at="2026-10-12T12:00:00-04:00",
    )

    response = client.get("/news/?year=2026")
    content = response.content.decode()

    assert response.status_code == 200
    assert current.title in content
    assert "Older report" not in content


@pytest.mark.django_db
def test_news_archive_filter_is_rendered_and_kept_in_pagination(client):
    for index in range(21):
        Article.objects.create(
            title=f"Filtered report {index:02d}",
            slug=f"filtered-report-{index:02d}",
            body="Report body",
            wordpress_url=f"https://iubase.com/filtered-report-{index:02d}/",
            published_at=timezone.now() - timedelta(days=index),
        )

    response = client.get("/news/?year=2026&month=12")
    content = response.content.decode()

    assert 'name="year"' in content
    assert 'name="month"' in content
    assert 'aria-label="Filter news by year"' in content
    assert 'aria-label="Filter news by month"' in content
    assert "/news/?year=2026&amp;month=12&amp;page=2" in content


@pytest.mark.django_db
def test_podcast_news_filter_paginates_podcast_episodes_only(client):
    for index in range(21):
        Article.objects.create(
            title=f"Paginated podcast episode {index:02d}",
            slug=f"paginated-podcast-episode-{index:02d}",
            body="Episode body",
            wordpress_url=f"https://iubase.com/paginated-podcast-episode-{index:02d}/",
            published_at=timezone.now() - timedelta(days=index),
            is_podcast_episode=True,
        )
    Article.objects.create(
        title="Non-podcast story among podcasts",
        slug="non-podcast-story-among-podcasts",
        body="Story body",
        wordpress_url="https://iubase.com/non-podcast-story-among-podcasts/",
        published_at=timezone.now(),
    )

    first_page = client.get("/news/podcasts/")

    assert first_page.status_code == 200
    assert b"Paginated podcast episode 00" in first_page.content
    assert b"Paginated podcast episode 19" in first_page.content
    assert b"Paginated podcast episode 20" not in first_page.content
    assert b"Non-podcast story among podcasts" not in first_page.content
    assert b'href="/news/podcasts/?page=2"' in first_page.content

    second_page = client.get("/news/podcasts/?page=2")

    assert second_page.status_code == 200
    assert b"Paginated podcast episode 20" in second_page.content
    assert b'href="/news/podcasts/"' in second_page.content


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


@pytest.mark.parametrize(
    ("legacy_url", "destination"),
    [
        ("/talking-hoosierbaseball/", "/news/podcasts/"),
        ("/?page_id=20", "/news/podcasts/"),
        ("/category/talking-hoosierbaseball/", "/news/podcasts/"),
        ("/future-hoosiers/", "/player_tracking/"),
        ("/?page_id=302", "/player_tracking/"),
        ("/hot-corner/", "/player_tracking/"),
        ("/?page_id=21", "/player_tracking/"),
        ("/hoosier-baseball-alumni-updated/", "/player_tracking/players/"),
        ("/?page_id=604", "/player_tracking/players/"),
        ("/contact/", "/about/"),
        ("/?page_id=23", "/about/"),
    ],
)
@pytest.mark.django_db
def test_legacy_wordpress_app_pages_redirect_to_current_apps(
    client, legacy_url, destination
):
    response = client.get(legacy_url)

    assert response.status_code == 301
    assert response["Location"] == destination


@pytest.mark.parametrize("scheme", ["http", "https"])
@pytest.mark.django_db
@override_settings(SPACES_CDN_DOMAIN="cdn.example")
def test_legacy_wordpress_upload_path_redirects_to_spaces_cdn(client, scheme):
    response = client.get(
        "/wp-content/uploads/2022/03/indiana-logo.png?version=2",
        secure=(scheme == "https"),
    )

    assert response.status_code == 301
    assert response["Location"] == (
        "https://cdn.example/wp-content/uploads/2022/03/indiana-logo.png?version=2"
    )
