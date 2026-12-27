import pytest
from datetime import datetime

from django.urls import reverse

from live_game_blog.tests.fixtures.games import (
    games,
    logged_user_schwarbs,
    user_not_logged_in,
    user_iubase17,
)
from live_game_blog.tests.fixtures.teams import teams
from live_game_blog.tests.fixtures.stadiums import stadiums
from live_game_blog.tests.fixtures.stadium_configs import stadium_configs
from live_game_blog.tests.fixtures.blog import entries
from live_game_blog.tests.fixtures.scoreboards import scoreboards
from conference.tests.fixtures.conf_teams import conf_teams
from conference.tests.fixtures.conferences import conferences
from django_project.tests import clean_text
from index import models as index_models

from live_game_blog.views import live_game_blog
from live_game_blog import models as lgb_models


this_year = datetime.today().year


@pytest.mark.django_db
def test_live_single_game_blog_page_renders(
    client,
    games,
    scoreboards,
    entries,
    conf_teams,
    conferences,
    logged_user_schwarbs,
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    assert "Joey" in response.content.decode()
    assert "Indiana at Kentucky," in response.content.decode()
    assert "(FINAL)" in response.content.decode()
    assert "Kentucky moves on to Super Regionals" in response.content.decode()
    assert "stats" in response.content.decode()
    assert "roster" in response.content.decode()
    assert "https://cdn.d1baseball.com/uploads/2023/12/21135542/southeastern-conference.png" in response.content.decode()
    assert index_models.TrafficCounter.objects.filter(
        page=str(games.iu_uk_mon)
    ).exists()


@pytest.mark.django_db
def test_live_game_blog_shared_header_contains_only_the_matchup_title(
    client, games, scoreboards, entries, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    content = response.content.decode()
    branding_title = content.split('<div class="site-branding-title">', 1)[1].split(
        "</div>", 1
    )[0]

    assert response.status_code == 200
    assert "Indiana" in branding_title
    assert "first pitch" not in branding_title
    assert "lgb-team-card" not in branding_title
    assert "lgb-featured-image" not in branding_title


@pytest.mark.django_db
def test_live_game_blog_places_weather_sidebar_beside_overview_above_blog_content(
    client, games, scoreboards, entries, conf_teams, conferences, stadium_configs
):
    game = games.iu_uk_mon
    game.stadium_config = stadium_configs.bart
    game.first_pitch_temp = 62
    game.first_pitch_wind_speed = 4
    game.first_pitch_wind_angle = 180
    game.first_pitch_weather_describe = "clear"
    game.save()

    response = client.get(reverse("live_game_blog", args=[game.pk]))
    content = response.content.decode()

    assert response.status_code == 200
    overview_layout = content.split('class="lgb-game-overview-layout"', 1)[1].split(
        'class="lgb-game-content-main"', 1
    )[0]
    assert 'class="lgb-game-overview"' in overview_layout
    assert 'class="lgb-weather-sidebar site-sidebar-column"' in overview_layout
    assert content.index('class="lgb-game-overview-layout"') < content.index(
        'class="lgb-game-content-main"'
    )


@pytest.mark.django_db
def test_live_game_blog_includes_canonical_and_social_preview_metadata(
    client, games, scoreboards, entries, conf_teams, conferences
):
    game = games.iu_uk_mon
    game.featured_image = "https://cdn.example/iu-kentucky.jpg"
    game.save()

    response = client.get(reverse("live_game_blog", args=[game.pk]))
    content = response.content.decode()
    canonical_url = f"https://iubase.com{reverse('live_game_blog', args=[game.pk])}"

    assert response.status_code == 200
    assert f'<link rel="canonical" href="{canonical_url}">' in content
    assert '<meta property="og:title" content="Indiana at Kentucky | IUBase Live Game Blog">' in content
    assert '<meta property="og:type" content="article">' in content
    assert f'<meta property="og:url" content="{canonical_url}">' in content
    assert '<meta property="og:image" content="https://cdn.example/iu-kentucky.jpg">' in content
    assert '<meta name="twitter:card" content="summary_large_image">' in content
    assert '<meta name="description" content="Live coverage of Indiana at Kentucky from IUBase.">' in content


@pytest.mark.django_db
def test_live_single_game_blog_page_renders_uniform_field_description(
    client, games, scoreboards, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_gm_fall.pk]))
    assert response.status_code == 200
    assert "The playing surface is all artificial." in response.content.decode()
    assert "Outfield distances at Bart Kaufman Field are 400 feet to center and 330 feet down the foul lines." in response.content.decode()
    assert "Indiana's dugout will be on the third base side." in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_renders_indiana_road_dugout_opposite_home_dugout(
    client, games, scoreboards, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_duke.pk]))
    assert response.status_code == 200
    assert "We expect Indiana's dugout to be on the first base side." in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_omits_dugout_side_when_indiana_is_not_playing(
    client, games, scoreboards, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.ucla_unc.pk]))
    assert response.status_code == 200
    assert "dugout" not in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_omits_dugout_side_when_unknown(
    client, games, scoreboards, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_coastal.pk]))
    assert response.status_code == 200
    assert "dugout" not in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_pops_up_for_invalid_dugout_data(
    admin_client, games, scoreboards, stadium_configs, conf_teams, conferences
):
    stadium_configs.bart.home_dugout = "invalid"
    stadium_configs.bart.save()
    response = admin_client.get(reverse("live_game_blog", args=[games.iu_gm_fall.pk]))
    assert response.status_code == 200
    assert "Invalid dugout data for Bart Kaufman Field" in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_pops_up_for_invalid_surface_data(
    admin_client, games, scoreboards, stadium_configs, conf_teams, conferences
):
    stadium_configs.bart.surface_inf = "invalid"
    stadium_configs.bart.save()
    response = admin_client.get(reverse("live_game_blog", args=[games.iu_gm_fall.pk]))
    assert response.status_code == 200
    assert "Invalid playing surface data for Bart Kaufman Field" in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_does_not_pop_up_for_null_field_data(
    admin_client, games, scoreboards, stadium_configs, conf_teams, conferences
):
    stadium_configs.bart.home_dugout = None
    stadium_configs.bart.surface_inf = None
    stadium_configs.bart.surface_out = None
    stadium_configs.bart.surface_mound = None
    stadium_configs.bart.save()
    response = admin_client.get(reverse("live_game_blog", args=[games.iu_gm_fall.pk]))
    assert response.status_code == 200
    assert "Invalid dugout" not in response.content.decode()
    assert "Invalid playing surface" not in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_renders_primarily_artificial_surface(
    client, games, scoreboards, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_far_future.pk]))
    assert response.status_code == 200
    assert "The playing surface is primarily artificial with a natural pitching mound." in response.content.decode()
    assert "Outfield distances at Kentucky Proud Park are 400 feet to center, 335 feet down the left field line, and 320 feet to right." in response.content.decode()


@pytest.mark.django_db
def test_live_single_game_blog_page_renders_primarily_natural_surface_with_artificial_infield(
    client, games, scoreboards, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_mixed_surface.pk]))
    assert response.status_code == 200
    assert "The playing surface is primarily natural with an artificial infield." in response.content.decode()


@pytest.mark.django_db
def test_live_single_completed_game_blog_page_does_not_show_live_stats_link(client, games, scoreboards, entries):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    assert "https://t.co/Odg1uF46xM" not in response.content.decode()


@pytest.mark.django_db
def test_live_single_in_progress_game_blog_page_renders_in_reverse_order(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_coastal_ip.pk]))
    assert response.status_code == 200
    output = response.content.decode()
    late = output.find("Pete Haas warming as the seventh starts")
    early = output.find("Gavin Seebold back out for the third inning")
    assert early != -1  # verifies early was found
    assert late < early


@pytest.mark.django_db
def test_live_single_in_progress_game_blog_page_renders_live_stats_link(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_coastal_ip.pk]))
    assert response.status_code == 200
    assert "http://stats.statbroadcast.com/broadcast/?id=499358" in response.content.decode()


@pytest.mark.django_db
def test_live_single_future_game_blog_page_renders_first_pitch_in_title(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_gm_fall.pk]))
    assert response.status_code == 200
    output = clean_text.get_and_clean_content_from_response(response)
    late = output.find("</title>")
    early = output.find(".m. first pitch")
    assert early != -1  # verifies early was found
    assert late > early


@pytest.mark.django_db
def test_live_single_in_progress_game_blog_page_renders_score_and_inning_in_title(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_coastal_ip.pk]))
    assert response.status_code == 200
    output = clean_text.get_and_clean_content_from_response(response)
    late = output.find("</title>")
    early = output.find("Indiana at Coastal Carolina, 0-6 Top 3")
    assert early != -1  # verifies early was found
    assert late > early
    assert "FINAL" not in output


@pytest.mark.django_db
def test_live_single_complete_game_blog_page_renders_score_in_title(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    output = clean_text.get_and_clean_content_from_response(response)
    late = output.find("</title>")
    early = output.find("Indiana at Kentucky, 2-4 Top 9 (FINAL)")
    assert early != -1  # verifies early was found
    assert late > early


@pytest.mark.django_db
def test_live_single_complete_game_blog_page_renders_in_chron_order(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    output = response.content.decode()
    late = output.find("Kentucky moves on to Super Regionals")
    early = output.find("Bothwell walks the first batter")
    assert early != -1  # verifies early was found
    assert late > early


@pytest.mark.django_db
def test_live_single_complete_game_blog_page_renders_final_scoreboard_at_top(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    output = response.content.decode()
    early = output.find('<table class="lgb-scoreboard-table">')
    late = output.find("Bothwell walks the first batter")
    assert early != -1  # verifies early was found
    assert late > early


@pytest.mark.django_db
def test_live_single_complete_game_blog_page_renders_photo_html(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    assert 'class="lgb-featured-image">' in response.content.decode()


@pytest.mark.django_db
def test_non_existent_game_raises_404_error(client, games, scoreboards, entries):
    response = client.get(reverse("live_game_blog", args=[58479574]))
    assert response.status_code == 404


@pytest.mark.django_db
def test_roster_url_renders_with_year_specified_and_adds_slash_before_year(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_duke.pk]))
    spring_year = live_game_blog.set_spring_year(games.iu_duke)
    assert response.status_code == 200
    assert f"https://iuhoosiers.com/sports/baseball/roster/{spring_year}/" in str(
        response.content
    )


@pytest.mark.django_db
def test_roster_url_renders_special_case_roster_academic_year(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_iowa.pk]))
    assert response.status_code == 200
    iowa_roster_url = f"https://hawkeyesports.com/sports/baseball/roster/season/{this_year + 2}-{this_year - 1997}"
    assert iowa_roster_url in response.content.decode()


@pytest.mark.django_db
def test_away_roster_url_renders_special_case_academic_year(games, teams):
    game = games.iu_duke
    game.away_team = teams.iowa
    spring_year = live_game_blog.set_spring_year(game)

    live_game_blog.set_roster_url_to_game_year(game, spring_year)

    expected_url = (
        "https://hawkeyesports.com/sports/baseball/roster/season/"
        f"{spring_year - 1}-{spring_year - 2000}"
    )
    assert game.away_team.roster == expected_url


@pytest.mark.django_db
def test_roster_url_renders_with_year_specified_and_keeps_slash_before_year(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_duke.pk]))
    spring_year = live_game_blog.set_spring_year(games.iu_duke)
    assert response.status_code == 200
    assert f"https://goduke.com/sports/baseball/roster/{spring_year}/" in str(
        response.content
    )


@pytest.mark.django_db
def test_roster_url_renders_with_last_year_specified_and_keeps_slash_before_year(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_duke_ly.pk]))
    spring_year = live_game_blog.set_spring_year(games.iu_duke_ly)
    assert response.status_code == 200
    assert f"https://goduke.com/sports/baseball/roster/{spring_year}/" in str(
        response.content
    )


@pytest.mark.django_db
def test_roster_url_fall_game_renders_with_next_spring_roster(
    client, games, scoreboards, entries
):
    response = client.get(reverse("live_game_blog", args=[games.iu_duke_23_fall.pk]))
    assert response.status_code == 200
    assert f"https://goduke.com/sports/baseball/roster/2024/" in response.content.decode()


@pytest.mark.django_db
def test_lgb_shows_weekday(client, games, scoreboards, entries):
    response = client.get(reverse("live_game_blog", args=[games.iu_duke_23_fall.pk]))
    assert response.status_code == 200
    assert "Wed, Oct. 4, 2023," in response.content.decode()


@pytest.mark.django_db
def test_lgb_shows_adds_and_edits_with_perms(admin_client, games, scoreboards, entries):
    response = admin_client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    assert "Add Blog Entry Only" in response.content.decode()
    assert "Add Blog Entry plus Scoreboard" in response.content.decode()
    assert "Edit Entry" in response.content.decode()
    assert "Edit Game Info" in response.content.decode()


@pytest.mark.django_db
def test_lgb_shows_month_and_day_hits_to_game_editors(
    admin_client, games, scoreboards, entries
):
    game = games.iu_uk_mon
    for _ in range(2):
        index_models.TrafficCounter.objects.create(
            page=str(game),
            timestamp=datetime.now().astimezone(),
            ip="127.0.0.1",
            user_agent="test browser",
        )
    for _ in range(3):
        index_models.TrafficCounter.objects.create(
            page=str(game),
            timestamp=datetime.now().astimezone(),
            ip="47.128.55.115",
            user_agent="Mozilla/5.0 (compatible; Bytespider; spider-feedback@example.com)",
        )

    response = admin_client.get(reverse("live_game_blog", args=[game.pk]))
    content = response.content.decode()
    game_admin_bar = content.split(
        '<nav class="site-admin-navigation" aria-label="Game administration">', 1
    )[1].split("</nav>", 1)[0]

    assert "Edit Game Info" in content
    assert "Month: 2 hits" in content
    assert "Day: 2 hits" in content
    assert "Edit Game Info" in game_admin_bar
    assert "Month: 2 hits" in game_admin_bar
    assert "Day: 2 hits" in game_admin_bar
    assert "Current Month&#x27;s Traffic" not in content
    assert "Delete Last Month&#x27;s Traffic" not in content


@pytest.mark.django_db
def test_lgb_does_not_query_traffic_for_user_without_game_edit_permission(
    client, games, logged_user_schwarbs, scoreboards, entries, monkeypatch
):
    def fail_if_traffic_is_queried(*args, **kwargs):
        raise AssertionError("Traffic should only be queried for game editors")

    monkeypatch.setattr(
        index_models.TrafficCounter.objects, "filter", fail_if_traffic_is_queried
    )

    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))

    assert response.status_code == 200
    assert "Month:" not in response.content.decode()
    assert "Day:" not in response.content.decode()


@pytest.mark.django_db
def test_lgb_shows_no_adds_or_edits_without_perms(client, games, logged_user_schwarbs, scoreboards, entries):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    assert "Add Blog Entry Only" not in response.content.decode()
    assert "Add Blog Entry plus Scoreboard" not in response.content.decode()
    assert "Edit Entry" not in response.content.decode()
    assert "Edit Game Info" not in response.content.decode()


@pytest.mark.django_db
def test_lgb_shows_no_adds_or_edits_not_logged_in(client, games, scoreboards, entries):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    assert response.status_code == 200
    assert "Add Blog Entry Only" not in response.content.decode()
    assert "Add Blog Entry plus Scoreboard" not in response.content.decode()
    assert "Edit Entry" not in response.content.decode()


@pytest.mark.django_db
def test_set_spring_year_sets_october_to_next_spring(games):
    assert live_game_blog.set_spring_year(games.iu_duke_23_fall) == 2024


@pytest.mark.django_db
def test_set_spring_year_sets_february_to_same_spring(games):
    assert live_game_blog.set_spring_year(games.iu_duke_69_spring) == 2069


@pytest.mark.django_db
def test_live_game_blog_team_details_use_crimson_standings_cards(
    client, games, scoreboards, entries, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    content = response.content.decode()

    assert response.status_code == 200
    assert content.count("lgb-team-card standings-group") == 2
    assert "lgb-team-card-heading" in content
    assert content.count('class="team-logo"') == 2
    assert '<img class="team-logo" src="' not in content.split("lgb-team-card standings-group", 1)[0]


@pytest.mark.django_db
def test_live_game_blog_entries_use_card_and_scoreboard_sections(
    client, games, scoreboards, entries, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    content = response.content.decode()

    assert 'class="lgb-entry-card"' in content
    assert 'class="lgb-entry-meta"' in content
    assert 'class="lgb-entry-scoreboard"' in content
    assert 'class="lgb-scoreboard-table"' in content
    assert "RUNS" in content
    assert "HITS" in content
    assert "ERR" in content
    assert 'class="lgb-scoreboard-value"' in content
    assert "<th>Team</th>" not in content
    assert "PART</th>" not in content
    assert "INN" in content
    assert "OUTS" in content
    assert 'class="lgb-scoreboard-status-table"' in content
    assert 'class="lgb-scoreboard-display"' in content


@pytest.mark.django_db
def test_live_game_blog_scoreboards_use_team_abbreviations(
    client, games, scoreboards, entries, conf_teams, conferences
):
    games.iu_uk_mon.away_team.abbreviation = "IU"
    games.iu_uk_mon.away_team.save()
    games.iu_uk_mon.home_team.abbreviation = "UK"
    games.iu_uk_mon.home_team.save()

    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    content = response.content.decode()

    assert response.status_code == 200
    assert ">IU</th>" in content
    assert ">UK</th>" in content


@pytest.mark.django_db
def test_cancelled_live_game_blog_status_strip_says_cancelled(
    client, games, scoreboards, entries, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_mo_rain.pk]))

    assert response.status_code == 200
    assert ">Cancelled</td>" in response.content.decode()


@pytest.mark.django_db
def test_scoreboard_values_use_compact_cells_for_single_digits(
    client, games, scoreboards, entries, conf_teams, conferences
):
    response = client.get(reverse("live_game_blog", args=[games.iu_uk_mon.pk]))
    content = response.content.decode()

    assert 'class="lgb-scoreboard-value lgb-scoreboard-value-compact"' in content
