import pytest

from django.urls import reverse

from live_game_blog.tests.fixtures.games import games
from live_game_blog.tests.fixtures.stadiums import stadiums
from live_game_blog.tests.fixtures.stadium_configs import stadium_configs
from accounts.tests.fixtures import (
    logged_user_schwarbs,
    user_not_logged_in,
    user_iubase17,
)
from live_game_blog.tests.fixtures.teams import teams
from live_game_blog.tests.fixtures.blog import entries
from live_game_blog.tests.fixtures.scoreboards import scoreboards


@pytest.mark.django_db
def test_games_list_page_renders_road_future(client, teams, games, scoreboards):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    expected = "Indiana <em>@</em> Coastal".replace(" ", "")
    actual = response.content.decode().replace(" ", "").replace("\\n", "")
    assert expected in actual


@pytest.mark.django_db
def test_games_index_shows_six_upcoming_games_in_cards(client, teams, games, scoreboards):
    response = client.get(reverse("games"))

    assert response.status_code == 200
    assert len(response.context["games"]) == 6
    assert "lgb-game-card" in response.content.decode()
    assert 'class="lgb-games-index-main"' in response.content.decode()
    assert response.content.decode().count('class="column-3"') == 1
    assert 'id="player-photo"' not in response.content.decode()
    assert 'class="lgb-game-stadium-image"' in response.content.decode()
    assert 'class="lgb-game-card lgb-game-card-indiana-home"' in response.content.decode()
    assert 'aria-label="Game index navigation"' in response.content.decode()
    assert "Upcoming Games" in response.content.decode()
    assert "Completed Games" in response.content.decode()
    assert "Full Season Schedule" in response.content.decode()
    assert "Recently Completed Games" not in response.content.decode()


@pytest.mark.django_db
def test_completed_game_card_image_priority(
    client, teams, games, scoreboards, stadium_configs
):
    scoreboard = scoreboards.score_uk_mon
    game = scoreboard.game
    game.stadium_config = stadium_configs.bart
    game.save()
    game.featured_image = "https://cdn.example/game-feature.jpg"
    game.save()

    response = client.get(reverse("games") + "?view=completed")
    content = response.content.decode()
    assert 'src="https://cdn.example/game-feature.jpg"' in content

    game.featured_image = ""
    game.save()
    response = client.get(reverse("games") + "?view=completed")
    content = response.content.decode()
    assert f'src="{game.stadium_config.photo}"' in content

    game.stadium_config.photo = ""
    game.stadium_config.save()
    response = client.get(reverse("games") + "?view=completed")
    assert "lgb-completed-card-image-placeholder" in response.content.decode()


@pytest.mark.django_db
def test_completed_schedule_cards_include_shared_scoreboard_and_location_style(
    client, teams, games, scoreboards
):
    games.iu_gm.neutral_site = False
    games.iu_gm.save()
    from live_game_blog import models as lgb_models

    lgb_models.Scoreboard.objects.create(
        game=games.iu_duke,
        scorekeeper=scoreboards.score_uk_mon.scorekeeper,
        game_status="final",
        inning_num=9,
        away_runs=4,
        home_runs=2,
        away_hits=7,
        home_hits=5,
        away_errors=1,
        home_errors=0,
    )
    response = client.get(reverse("schedule"))
    content = response.content.decode()

    assert response.status_code == 200
    assert 'class="lgb-scoreboard-display"' in content
    assert "lgb-game-card-indiana-home" in content
    assert "lgb-game-card-neutral" in content
    assert "lgb-game-card-indiana-away" in content


@pytest.mark.django_db
def test_completed_game_card_shows_event_above_scoreboard(
    client, teams, games, scoreboards
):
    game = scoreboards.score_uk_mon.game
    game.event = "Championship Series"
    game.save()

    response = client.get(reverse("games") + "?view=completed")
    content = response.content.decode()

    assert '<p class="lgb-completed-game-event"><em>Championship Series</em></p>' in content


@pytest.mark.django_db
def test_cancelled_game_card_says_cancelled_in_status_strip(
    client, teams, games, scoreboards
):
    scoreboard = scoreboards.score_uk_mon
    scoreboard.game_status = "cancelled"
    scoreboard.save()

    response = client.get(reverse("games") + "?view=completed")

    assert response.status_code == 200
    assert "Cancelled" in response.content.decode()


@pytest.mark.django_db
def test_games_list_page_renders_neutral_future(client, teams, games):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    assert "vs." in response.content.decode()


@pytest.mark.django_db
def test_neutral_game_uses_neutral_card_color_even_when_indiana_is_home(
    client, teams, games
):
    response = client.get(reverse("games"))
    content = response.content.decode()

    assert 'class="lgb-game-card lgb-game-card-neutral"' in content


@pytest.mark.django_db
def test_games_list_page_does_not_render_canc_games(client, teams, games, scoreboards):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    assert "Coastal Carolina" in response.content.decode()
    assert "Miami" not in response.content.decode()


@pytest.mark.django_db
def test_games_list_page_does_not_render_past_games(client, teams, games, scoreboards):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    content = response.content.decode()
    upcoming_games = content.split('aria-label="Upcoming games"', 1)[1].split(
        "</section>", 1
    )[0]
    assert "Coastal Carolina" in upcoming_games
    assert "Kentucky" not in upcoming_games


@pytest.mark.django_db
def test_games_list_page_renders_add_game_if_staff(
    admin_client, teams, games, scoreboards
):
    response = admin_client.get(reverse("games"))
    assert response.status_code == 200
    assert "Add game" in response.content.decode()
    assert 'aria-label="Game administration"' in response.content.decode()


@pytest.mark.django_db
def test_games_list_page_no_add_game_if_user_has_no_perms(
    client, logged_user_schwarbs, teams, games, scoreboards
):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    assert "Add game" not in response.content.decode()


@pytest.mark.django_db
def test_games_list_shows_event(client, teams, games, scoreboards):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    assert "George Mason" in response.content.decode()
    assert "Fall exhibition" in response.content.decode()


@pytest.mark.django_db
def test_games_list_page_does_not_render_four_games_out(
    client, teams, games, scoreboards
):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    assert "George Mason" in response.content.decode()
    assert "Miami" not in response.content.decode()


@pytest.mark.django_db
def test_games_list_page_renders_logo(client, teams, games):
    response = client.get(reverse("games"))
    assert response.status_code == 200
    assert f"cdn.d1baseball" in response.content.decode()


@pytest.mark.django_db
def test_past_game_renders_partial_with_weekday(client, teams, games, scoreboards):
    response = client.get(
        reverse("past_games"),
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    assert "Wed, Oct. 4, 2023," in response.content.decode()


@pytest.mark.django_db
def test_completed_game_filter_uses_year_and_month(client, teams, games, scoreboards):
    response = client.get(
        reverse("past_games") + "?year=2023&month=10",
        HTTP_HX_REQUEST="true",
    )
    content = response.content.decode()

    assert response.status_code == 200
    assert "Oct. 4, 2023" in content
    assert "Oct. 16, 2026" not in content


@pytest.mark.django_db
def test_past_game_renders_partial_with_seed_and_score(
    client, teams, games, scoreboards
):
    response = client.get(
        reverse("past_games"),
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    assert "Kentucky Wildcats (1-seed): 4" in response.content.decode()
    assert "Wed, Oct. 4, 2023," in response.content.decode()


@pytest.mark.django_db
def test_past_game_partial_redirects_to_games_when_not_requested_by_HTMX(
    client, teams, games, scoreboards
):
    response = client.get(reverse("past_games"))
    assert response.status_code == 302
    response = client.get(
        reverse("past_games"),
        follow=True,
    )
    assert response.status_code == 200
    expected = "Indiana<em>@</em>Coastal".replace(" ", "")
    actual = response.content.decode().replace(" ", "").replace("\\n", "")
    assert expected in actual
    assert "Kentucky-4" not in response.content.decode()
