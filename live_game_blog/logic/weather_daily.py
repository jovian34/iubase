import math
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from django.utils import timezone

from live_game_blog import models as lgb_models
from live_game_blog.logic import location, wind


def get_and_set_weather_data_daily():
    seven_days_from_now = timezone.now() + timedelta(days=7)
    forty_seven_hours_from_now = timezone.now() + timedelta(hours=47)
    api_key = os.environ.get("WEATHER_API_KEY")
    get_weather_and_set_data_for_games_more_than_one_week_out(
        seven_days_from_now, api_key
    )

    games_two_to_seven_days_out = lgb_models.Game.objects.filter(
        first_pitch__gt=forty_seven_hours_from_now,
        first_pitch__lte=seven_days_from_now,
    )
    for game in games_two_to_seven_days_out:
        lat, long = location.get_lat_and_long_of_stadium(game)
        forecast = get_weather_data_more_than_one_week_out(game, lat, long, api_key)
        game.first_pitch_temp = forecast["temp"]["day"]
        game.first_pitch_feels_like = forecast["feels_like"]["day"]
        game.first_pitch_wind_speed = forecast["wind_speed"]
        game.first_pitch_wind_angle = wind.convert_wind_direction_to_opposite(forecast["wind_deg"])
        game.first_pitch_wind_gusts = forecast.get("wind_gust")
        game.first_pitch_weather_describe = forecast["weather"][0]["description"]
        game.gameday_sunset = datetime.fromtimestamp(forecast["sunset"], tz=timezone.UTC)
        print(game.gameday_sunset)
        game.save()


def get_weather_and_set_data_for_games_more_than_one_week_out(
    seven_days_from_now, api_key
):
    five_hundred_days_from_now = timezone.now() + timedelta(days=500)
    games_seven_days_out = lgb_models.Game.objects.filter(
        first_pitch__gt=seven_days_from_now,
        first_pitch__lte=five_hundred_days_from_now,
    )
    for game in games_seven_days_out:
        lat, long = location.get_lat_and_long_of_stadium(game)
        try:
            data_dict = get_weather_data_more_than_one_week_out(game, lat, long, api_key)
        except ValueError as exc:
            print(f"Skipping weather update for {game}: {exc}")
            continue
        save_weather_data_more_than_one_week_out(game, data_dict)


def get_weather_data_more_than_one_week_out(game, lat, long, api_key):
    # The v4 daily timeline returns at most 10 records per page. Follow the
    # service-provided pagination links until the requested day is found.
    start = int(game.first_pitch.timestamp())
    api_url = f"https://api.openweathermap.org/data/4.0/onecall/timeline/1day?lat={lat}&lon={long}&start={start}&cnt=10&units=imperial&appid={api_key}"
    target_date = game.first_pitch.date()
    seen_urls = set()
    response_dates = []

    while api_url and api_url not in seen_urls:
        seen_urls.add(api_url)
        data_dict = get_weather_data_dict(api_url)
        response_dates.extend(
            datetime.fromtimestamp(day["dt"], tz=timezone.UTC).date().isoformat()
            for day in data_dict.get("data", [])
        )
        matching_day = next(
            (
                day
                for day in data_dict.get("data", [])
                if datetime.fromtimestamp(day["dt"], tz=timezone.UTC).date()
                == target_date
            ),
            None,
        )
        if matching_day is not None:
            return matching_day

        page_dates = [
            datetime.fromtimestamp(day["dt"], tz=timezone.UTC).date()
            for day in data_dict.get("data", [])
        ]
        if page_dates and target_date < min(page_dates):
            api_url = data_dict.get("prev")
        elif page_dates and target_date > max(page_dates):
            api_url = data_dict.get("next")
        else:
            api_url = data_dict.get("next") or data_dict.get("prev")

    raise ValueError(
        f"No daily weather record returned for {target_date}; response dates: "
        f"{response_dates}"
    )


def get_daily_forecast_for_game(data_dict, game):
    location_timezone = ZoneInfo(data_dict["timezone"])
    target_date = game.first_pitch.astimezone(location_timezone).date()
    matching_day = next(
        (
            day
            for day in data_dict["data"]
            if datetime.fromtimestamp(day["dt"], tz=timezone.UTC).date()
            == target_date
        ),
        None,
    )
    if matching_day is None:
        raise ValueError(
            f"No daily weather record returned for {target_date}; response dates: "
            f"{[datetime.fromtimestamp(day['dt'], tz=timezone.UTC).isoformat() for day in data_dict['data']]}"
        )
    return matching_day


def get_weather_data_dict(api_url):
    r = requests.get(api_url, timeout=30)
    print(f"Weather API status: {r.status_code}; body: {r.text}")
    r.raise_for_status()
    return r.json()

def save_weather_data_more_than_one_week_out(game, data_dict):
    edit_game = lgb_models.Game.objects.get(pk=game.pk)
    edit_game.first_pitch_temp = data_dict["temp"]["day"]
    edit_game.first_pitch_feels_like = data_dict["feels_like"]["day"]
    edit_game.first_pitch_wind_speed = data_dict["wind_speed"]
    edit_game.first_pitch_wind_angle = wind.convert_wind_direction_to_opposite(data_dict["wind_deg"])
    edit_game.first_pitch_weather_describe = data_dict["weather"][0]["description"]
    edit_game.first_pitch_wind_gusts = data_dict.get("wind_gust")
    edit_game.gameday_sunset = datetime.fromtimestamp(data_dict["sunset"], tz=timezone.UTC)
    print(edit_game)
    edit_game.save()


def make_description_from_predicted_rain(data_dict, edit_game):
    rain = float(data_dict["precipitation"]["total"])  # in mm
    if rain > 50:
        edit_game.first_pitch_weather_describe = "heavy rain"
    elif rain > 25:
        edit_game.first_pitch_weather_describe = "moderate rain"
    elif rain > 0:
        edit_game.first_pitch_weather_describe = "light rain"
    else:
        edit_game.first_pitch_weather_describe = "no rain"
