from types import SimpleNamespace

import pytest
from django.utils import timezone

from django import urls
from django.template.defaultfilters import floatformat

from live_game_blog.tests.fixtures.games import games
from live_game_blog.tests.fixtures.stadiums import stadiums
from live_game_blog.tests.fixtures.stadium_configs import stadium_configs
from live_game_blog.tests.fixtures.home_stadium import home_stadium
from live_game_blog.tests.fixtures.scoreboards import scoreboards
from live_game_blog.tests.fixtures.teams import teams

from accounts.tests.fixtures import user_not_logged_in

from live_game_blog import models as lgb_models
from live_game_blog.logic import weather_daily, weather_hourly


@pytest.mark.parametrize(
    ("rain_total", "expected_description"),
    (
        ("51", "heavy rain"),
        ("50", "moderate rain"),
        ("26", "moderate rain"),
        ("25", "light rain"),
        ("1", "light rain"),
        ("0", "no rain"),
    ),
)
def test_predicted_rain_description_uses_precipitation_thresholds(
    rain_total,
    expected_description,
):
    game = SimpleNamespace(first_pitch_weather_describe=None)
    weather_data = {
        "precipitation": {
            "total": rain_total,
        },
    }

    weather_daily.make_description_from_predicted_rain(weather_data, game)

    assert game.first_pitch_weather_describe == expected_description


@pytest.mark.django_db
def test_get_weather_for_game_over_one_week_and_render(
    client,
    games, 
    stadiums, 
    stadium_configs, 
    home_stadium,
    scoreboards,
    user_not_logged_in
):
    weather_daily.get_and_set_weather_data_daily()
    fut_games = lgb_models.Game.objects.get(pk=games.iu_uk_far_future.pk)
    assert fut_games.home_team.team_name == "Indiana"
    assert fut_games.first_pitch_temp > -30
    assert fut_games.first_pitch_temp < 120
    assert fut_games.first_pitch_wind_speed
    assert fut_games.first_pitch_wind_angle is not None
    assert fut_games.first_pitch_weather_describe
    response = client.get(urls.reverse("live_game_blog", args=[games.iu_uk_far_future.pk]))
    assert fut_games.first_pitch_weather_describe in response.content.decode()
    temp = floatformat(fut_games.first_pitch_temp, 0)
    expected = f"{temp}&deg;F"
    assert expected in response.content.decode()


@pytest.mark.django_db
def test_get_weather_for_game_more_than_five_months_out(
    games, stadiums, stadium_configs, home_stadium, scoreboards
):
    game = lgb_models.Game.objects.create(
        home_team=games.iu_uk_far_future.home_team,
        away_team=games.iu_uk_far_future.away_team,
        neutral_site=False,
        first_pitch=timezone.now() + timezone.timedelta(days=160),
        stadium_config=stadium_configs.proud,
    )

    weather_daily.get_and_set_weather_data_daily()

    game.refresh_from_db()
    assert game.first_pitch_temp is not None
    assert -30 < game.first_pitch_temp < 120
    assert game.first_pitch_wind_speed is not None
    assert game.first_pitch_wind_angle is not None
    assert game.first_pitch_weather_describe


@pytest.mark.django_db
def test_missing_long_range_daily_forecast_is_skipped(
    games, stadium_configs, capsys, monkeypatch
):
    def missing_forecast(*args, **kwargs):
        raise ValueError("No daily weather record returned for 2027-05-15")

    monkeypatch.setattr(
        weather_daily,
        "get_weather_data_more_than_one_week_out",
        missing_forecast,
    )
    games.iu_uk_far_future.neutral_site = True
    games.iu_uk_far_future.stadium_config = stadium_configs.proud
    games.iu_uk_far_future.save()
    original_filter = weather_daily.lgb_models.Game.objects.filter

    def only_test_game(*args, **kwargs):
        return original_filter(pk=games.iu_uk_far_future.pk)

    monkeypatch.setattr(weather_daily.lgb_models.Game.objects, "filter", only_test_game)

    weather_daily.get_weather_and_set_data_for_games_more_than_one_week_out(
        timezone.now() + timezone.timedelta(days=7), "test-api-key"
    )

    captured = capsys.readouterr()
    assert "Skipping weather update" in captured.out
    assert "No daily weather record returned for 2027-05-15" in captured.out


@pytest.mark.django_db
def test_get_weather_for_game_between_two_days_and_one_week_and_render(
    client,
    games, 
    stadiums, 
    stadium_configs, 
    home_stadium,
    scoreboards,
    user_not_logged_in
):
    weather_daily.get_and_set_weather_data_daily()
    fut_games = lgb_models.Game.objects.get(pk=games.iu_mo.pk)
    assert fut_games.home_team.team_name == "Indiana"
    assert fut_games.first_pitch_temp > -30
    assert fut_games.first_pitch_temp < 120
    assert fut_games.first_pitch_wind_speed
    assert fut_games.first_pitch_wind_angle is not None
    assert fut_games.first_pitch_weather_describe
    # OpenWeather v4 only includes wind_gust when available.
    assert fut_games.first_pitch_feels_like
    if fut_games.gameday_sunset.hour < 12:
        sunset = fut_games.gameday_sunset.hour + 24
    else:
        sunset = fut_games.gameday_sunset.hour
    assert sunset > 21
    assert sunset < 27
    response = client.get(urls.reverse("live_game_blog", args=[games.iu_mo.pk]))
    temp = floatformat(fut_games.first_pitch_temp, 0)
    expected = f"{temp}&deg;F"
    assert expected in response.content.decode()


@pytest.mark.django_db
def test_get_weather_for_game_between_now_and_two_days_and_render(
    client,
    games, 
    stadiums, 
    stadium_configs, 
    home_stadium,
    scoreboards,
    user_not_logged_in
):
    weather_hourly.get_and_set_weather_data_hourly()
    fut_games = lgb_models.Game.objects.get(pk=games.iu_coastal_tom.pk)
    assert fut_games.home_team.team_name == "Coastal Carolina"
    assert fut_games.first_pitch_temp > -30
    assert fut_games.first_pitch_temp < 120
    assert fut_games.first_pitch_wind_speed
    assert fut_games.first_pitch_wind_angle is not None
    assert fut_games.first_pitch_weather_describe
    assert fut_games.first_pitch_wind_gusts
    assert fut_games.first_pitch_feels_like
    response = client.get(urls.reverse("live_game_blog", args=[games.iu_coastal_tom.pk]))
    temp = floatformat(fut_games.first_pitch_temp, 0)
    expected = f"{temp}&deg;F"
    assert expected in response.content.decode()
