import pytest
import os
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit
from django.contrib.auth import get_user_model
from django.conf import settings
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from index import models as index_models
from conference import models as conf_models
from live_game_blog.tests.fixtures.teams import teams
from live_game_blog.models import Game, Scoreboard
from player_tracking.models import AnnualRoster, Player
from news.models import Article
from conference.logic import year as conference_year


def test_primary_site_domain_is_allowed():
    assert "iubase.com" in settings.ALLOWED_HOSTS


@pytest.mark.django_db
def test_homepage_renders_at_the_site_root(client):
    response = client.get("")
    assert response.status_code == 200
    content = response.content.decode()
    assert "IUBase - Hoosier Baseball Coverage" not in content
    assert "Independent coverage of the Indiana University Baseball Program" in content
    assert 'alt="iubase.com logo"' in content
    assert "Follow the Hoosiers all season long." not in content
    assert "Explore IUBase" not in content
    assert "Latest News" in content
    assert 'class="home-news-grid"' not in content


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
        "news:podcasts",
        "games",
        "pt_index",
        "conf_index",
    ):
        assert f'href="{reverse(route_name)}"'.encode() in response.content

    primary_navigation = response.content.decode().split(
        'class="primary-navigation"', 1
    )[1].split("</nav>", 1)[0]
    assert f'href="{reverse("news:podcasts")}"' in primary_navigation


@pytest.mark.django_db
def test_homepage_has_separate_news_and_podcast_cards(client):
    content = client.get("/").content.decode()

    assert '<a class="home-app-card" href="/news/podcasts/">' in content
    assert "<h3>Latest Podcast Episode</h3>" in content
    assert "Latest News" in content
    assert 'class="home-app-card-accent"' in content
    assert content.index('class="home-app-card-accent"') < content.index("<h3>Latest News</h3>")


@pytest.mark.django_db
def test_homepage_latest_news_card_uses_newest_non_podcast_article(client):
    Article.objects.create(
        title="Latest feature story",
        slug="latest-feature-story",
        body="News body",
        wordpress_url="https://iubase.com/latest-feature-story/",
        published_at="2026-12-20T12:00:00-05:00",
        featured_image_url="https://cdn.example/latest-story.jpg",
    )
    Article.objects.create(
        title="Newer podcast episode",
        slug="newer-podcast-episode",
        body="Podcast body",
        wordpress_url="https://iubase.com/newer-podcast-episode/",
        published_at="2026-12-21T12:00:00-05:00",
        is_podcast_episode=True,
    )

    response = client.get("/")
    content = response.content.decode()
    news_card = content.split('<a class="home-app-card"', 1)[1].split(
        '<a class="home-app-card"', 1
    )[0]

    assert response.status_code == 200
    assert "<h3>Latest News</h3>" in news_card
    assert 'href="/latest-feature-story/"' in news_card
    assert 'src="https://cdn.example/latest-story.jpg"' in news_card
    assert "Latest feature story" in news_card
    assert "Newer podcast episode" not in news_card


@pytest.mark.django_db
def test_homepage_latest_podcast_card_uses_newest_podcast_episode(client):
    Article.objects.create(
        title="Latest podcast episode",
        slug="latest-podcast-episode",
        body="Podcast body",
        wordpress_url="https://iubase.com/latest-podcast-episode/",
        published_at="2026-12-20T12:00:00-05:00",
        is_podcast_episode=True,
        featured_image_url="https://cdn.example/latest-podcast.jpg",
    )
    Article.objects.create(
        title="Older podcast episode",
        slug="older-podcast-episode",
        body="Older podcast body",
        wordpress_url="https://iubase.com/older-podcast-episode/",
        published_at="2026-12-19T12:00:00-05:00",
        is_podcast_episode=True,
    )
    Article.objects.create(
        title="Newer news story",
        slug="newer-news-story",
        body="News body",
        wordpress_url="https://iubase.com/newer-news-story/",
        published_at="2026-12-21T12:00:00-05:00",
    )

    response = client.get("/")
    content = response.content.decode()
    podcast_card = content.split('<a class="home-app-card"', 2)[2].split(
        '<a class="home-app-card"', 1
    )[0]

    assert response.status_code == 200
    assert "<h3>Latest Podcast Episode</h3>" in podcast_card
    assert 'href="/latest-podcast-episode/"' in podcast_card
    assert 'src="https://cdn.example/latest-podcast.jpg"' in podcast_card
    assert "Latest podcast episode" in podcast_card
    assert "December 20, 2026" in podcast_card
    assert "Older podcast episode" not in podcast_card
    assert "Newer news story" not in podcast_card


@pytest.mark.django_db
def test_homepage_live_game_card_prioritizes_in_progress_next_then_last_game(
    client, teams
):
    now = timezone.now()
    scorekeeper = get_user_model().objects.create_user(username="scorekeeper")
    last_game = Game.objects.create(
        home_team=teams.indiana,
        away_team=teams.kentucky,
        first_pitch=now - timedelta(days=2),
    )
    next_game = Game.objects.create(
        home_team=teams.indiana,
        away_team=teams.kentucky,
        first_pitch=now + timedelta(days=1),
    )
    in_progress_game = Game.objects.create(
        home_team=teams.indiana,
        away_team=teams.kentucky,
        first_pitch=now - timedelta(hours=2),
    )
    last_scoreboard = Scoreboard.objects.create(
        game=last_game,
        scorekeeper=scorekeeper,
        game_status="final",
    )
    in_progress_scoreboard = Scoreboard.objects.create(
        game=in_progress_game,
        scorekeeper=scorekeeper,
        game_status="in-progress",
    )

    response = client.get("/")
    content = response.content.decode()
    lgb_card = content.split('<a class="home-app-card"', 3)[3].split(
        '<a class="home-app-card"', 1
    )[0]
    assert f'href="{reverse("live_game_blog", args=[in_progress_game.pk])}"' in lgb_card

    in_progress_scoreboard.game_status = "final"
    in_progress_scoreboard.save()
    response = client.get("/")
    content = response.content.decode()
    lgb_card = content.split('<a class="home-app-card"', 3)[3].split(
        '<a class="home-app-card"', 1
    )[0]
    assert f'href="{reverse("live_game_blog", args=[next_game.pk])}"' in lgb_card

    next_game.first_pitch = now - timedelta(days=1)
    next_game.save()
    response = client.get("/")
    content = response.content.decode()
    lgb_card = content.split('<a class="home-app-card"', 3)[3].split(
        '<a class="home-app-card"', 1
    )[0]
    assert f'href="{reverse("live_game_blog", args=[in_progress_game.pk])}"' in lgb_card


@pytest.mark.django_db
def test_homepage_live_game_card_ignores_stale_in_progress_game_for_future_game(
    client, teams
):
    now = timezone.now()
    scorekeeper = get_user_model().objects.create_user(username="scorekeeper")
    stale_game = Game.objects.create(
        home_team=teams.indiana,
        away_team=teams.kentucky,
        first_pitch=now - timedelta(days=2),
    )
    next_game = Game.objects.create(
        home_team=teams.indiana,
        away_team=teams.kentucky,
        first_pitch=now + timedelta(days=1),
    )
    Scoreboard.objects.create(
        game=stale_game,
        scorekeeper=scorekeeper,
        game_status="in-progress",
        update_time=now - timedelta(days=2),
    )
    Scoreboard.objects.create(
        game=stale_game,
        scorekeeper=scorekeeper,
        game_status="final",
        update_time=now - timedelta(days=1),
    )

    response = client.get("/")
    content = response.content.decode()
    lgb_card = content.split('<a class="home-app-card"', 3)[3].split(
        '<a class="home-app-card"', 1
    )[0]

    assert f'href="{reverse("live_game_blog", args=[next_game.pk])}"' in lgb_card


@pytest.mark.django_db
def test_homepage_player_tracking_card_links_to_next_spring_roster_and_uses_roster_action_photo(
    client, teams
):
    today = date.today()
    season_year = today.year + (1 if today.month in [11, 12] else 0)
    eligible_photos = {
        "https://cdn.example/spring-player-one-action.jpg",
        "https://cdn.example/spring-player-two-action.jpg",
    }
    for index, photo in enumerate(eligible_photos, start=1):
        player = Player.objects.create(
            first=f"Spring{index}",
            last="Player",
            hsgrad_year=season_year,
            action_shot=photo,
        )
        AnnualRoster.objects.create(
            spring_year=season_year,
            team=teams.indiana,
            player=player,
            status="Spring Roster",
            primary_position="Pitcher",
        )
    ineligible_player = Player.objects.create(
        first="Previous",
        last="Player",
        hsgrad_year=season_year - 1,
        action_shot="https://cdn.example/previous-roster-action.jpg",
    )
    AnnualRoster.objects.create(
        spring_year=season_year - 1,
        team=teams.indiana,
        player=ineligible_player,
        status="Spring Roster",
        primary_position="Pitcher",
    )

    response = client.get("/")
    content = response.content.decode()
    player_tracking_card = content.split('<a class="home-app-card"', 4)[4].split(
        '<a class="home-app-card"', 1
    )[0]

    assert f'href="{reverse("spring_roster", args=[season_year])}"' in player_tracking_card
    assert any(f'src="{photo}"' in player_tracking_card for photo in eligible_photos)
    assert "previous-roster-action.jpg" not in player_tracking_card


@pytest.mark.django_db
def test_homepage_conference_card_shows_image_and_links_to_upcoming_schedule(client):
    response = client.get("/")
    content = response.content.decode()
    conference_card = content.split('<a class="home-app-card"', 4)[4].split(
        '<a class="home-app-card"', 1
    )[0]

    assert f'href="{reverse("conf_schedule", args=[conference_year.get_spring_year()])}"' in conference_card
    assert 'src="https://live.staticflickr.com/65535/54537696957_ae0aa0a843_c.jpg"' in conference_card


@pytest.mark.django_db
def test_legacy_index_route_redirects_to_main_homepage(client):
    response = client.get("/index/")

    assert response.status_code == 301
    assert response["Location"] == "/"


@pytest.mark.django_db
def test_home_navigation_shows_traffic_controls_only_to_permitted_users(
    admin_client, client
):
    admin_content = admin_client.get("/").content.decode()
    public_content = client.get("/").content.decode()

    assert "Current Month&#x27;s Traffic" in admin_content or "Current Month's Traffic" in admin_content
    assert 'hx-delete="/index/last_months_traffic"' in admin_content
    assert "Current Month&#x27;s Traffic" not in public_content
    assert 'hx-delete="/index/last_months_traffic"' not in public_content
    assert 'aria-label="Site administration"' in admin_content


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
