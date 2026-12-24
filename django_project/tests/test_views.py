import pytest
import os
from urllib.parse import parse_qs, urlsplit
from django.contrib.auth import get_user_model
from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from index import models as index_models
from conference import models as conf_models
from live_game_blog.tests.fixtures.teams import teams


def test_primary_site_domain_is_allowed():
    assert "iubase.com" in settings.ALLOWED_HOSTS


@pytest.mark.django_db
def test_homepage_renders_at_the_site_root(client):
    response = client.get("")
    assert response.status_code == 200


@pytest.mark.django_db
def test_player_tracking_and_conference_pages_have_shared_social_metadata(client):
    pages = (
        ("/player_tracking/", "Player Tracking"),
        ("/conference/index/", "B1G Conference Apps"),
    )

    for path, title in pages:
        response = client.get(path)
        content = response.content.decode()

        assert response.status_code == 200
        assert f'<link rel="canonical" href="https://iubase.com{path}">' in content
        assert f'<meta property="og:title" content="{title}">' in content
        assert '<meta property="og:type" content="website">' in content
        assert '<meta name="twitter:card" content="summary_large_image">' in content


@pytest.mark.django_db
def test_homepage_links_to_news_and_existing_apps(client):
    response = client.get("")
    assert response.status_code == 200
    for route_name in (
        "news:index",
        "games",
        "pt_index",
        "conf_index",
    ):
        assert f'href="{reverse(route_name)}"'.encode() in response.content


@pytest.mark.django_db
def test_homepage_shows_latest_result_year_standings_in_standings_order(
    client, teams
):
    conf_models.ConfSeries.objects.create(
        home_team=teams.iowa,
        away_team=teams.indiana,
        home_wins=2,
        away_wins=1,
        start_date="2025-03-07",
    )
    conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        home_wins=2,
        away_wins=1,
        start_date="2026-03-06",
    )
    for spring_year in (2025, 2026):
        conf_models.TeamRpi.objects.create(
            team=teams.indiana,
            rpi_rank=1,
            spring_year=spring_year,
        )
        conf_models.TeamRpi.objects.create(
            team=teams.iowa,
            rpi_rank=2,
            spring_year=spring_year,
        )

    response = client.get("/")
    content = response.content.decode()

    assert 'class="home-standings-bar"' in content
    assert 'aria-label="View 2026 B1G standings"' in content
    assert 'href="/conference/standings/2026/"' in content
    assert content.index(teams.indiana.logo) < content.index(teams.iowa.logo)


@pytest.mark.django_db
def test_shared_footer_links_to_news_and_about_on_multiple_pages(client):
    for path in ("/", reverse("news:index"), reverse("about")):
        response = client.get(path)
        assert response.status_code == 200
        footer = response.content.split(b"<footer>", 1)[1].split(b"</footer>", 1)[0]
        assert b'<a href="/news/">Browse all news</a>' in footer
        assert b'<a href="/about/">About IUBase</a>' in footer


@pytest.mark.django_db
def test_shared_footer_has_accessible_social_links_with_icons(client):
    response = client.get("/")
    assert response.status_code == 200
    footer = response.content.split(b"<footer>", 1)[1].split(b"</footer>", 1)[0]

    social_links = (
        (b"https://x.com/iubase17", b"X"),
        (b"https://www.instagram.com/iubase/", b"Instagram"),
        (b"https://bsky.app/profile/iubase17.bsky.social", b"Bluesky"),
        (
            b"https://www.facebook.com/groups/1190112374390982",
            b"Facebook",
        ),
    )
    assert b'<nav class="social-navigation" aria-label="Social media">' in footer
    for href, label in social_links:
        assert b'href="' + href + b'"' in footer
        assert b'aria-label="' + label + b'"' in footer
    assert footer.count(b"<svg") == len(social_links)
    assert footer.count(b'aria-hidden="true"') == len(social_links)


@pytest.mark.django_db
def test_about_page_logs_anonymous_visit(client):
    response = client.get(reverse("about"))

    assert response.status_code == 200
    assert index_models.TrafficCounter.objects.filter(page="About IUBase").exists()


@pytest.mark.django_db
def test_authenticated_non_editor_visit_is_logged(client):
    reader = get_user_model().objects.create_user(
        username="signed-in-reader",
        email="reader@example.com",
        password="password",
    )
    client.force_login(reader)

    response = client.get(reverse("about"))

    assert response.status_code == 200
    assert index_models.TrafficCounter.objects.filter(page="About IUBase").exists()


@pytest.mark.django_db
@override_settings(ALLOWED_HOSTS=["apps.iubase.com"])
def test_legacy_apps_host_redirects_to_https_site_preserving_path_and_query(client):
    response = client.get(
        "/news/?source=apps-home",
        HTTP_HOST="apps.iubase.com",
    )

    assert response.status_code == 301
    assert response["Location"] == "https://iubase.com/news/?source=apps-home"


def test_robot_dot_txt_renders(client):
    response = client.get("/robots.txt")
    assert "Perplexity-User" in str(response.content)
    assert b"Sitemap: https://iubase.com/sitemap.xml" in response.content
    assert response.status_code == 200
    assert response["content-type"] == "text/plain"


@pytest.mark.django_db
def test_django_admin_renders(admin_client):
    response = admin_client.get(f"/{os.getenv('ADMIN_WORD')}/")
    assert response.status_code == 200


@pytest.mark.django_db
def test_unauthenticated_django_admin_access_uses_google_login(client):
    admin_path = os.getenv("ADMIN_WORD", "admin").strip("/") or "admin"

    response = client.get(f"/{admin_path}/", follow=True)

    google_login_urls = [
        urlsplit(url)
        for url, _status in response.redirect_chain
        if urlsplit(url).path == "/accounts/google/login/"
    ]
    assert google_login_urls
    assert parse_qs(google_login_urls[0].query).get("next") == [f"/{admin_path}/"]


@pytest.mark.django_db
def test_save_traffic_data_stores_fw_ip(client):
    response = client.get(
        "",
        follow=True,
        HTTP_X_FORWARDED_FOR="82.83.85.88",
    )
    assert response.status_code == 200
    last_traffic = index_models.TrafficCounter.objects.last()
    assert last_traffic.ip == "82.83.85.88"
