import os
from datetime import timedelta

from django.utils import timezone

from live_game_blog import models as lgb_models
from live_game_blog.logic import location, weather_daily, wind


def get_and_set_weather_data_hourly():
    forty_seven_hours_from_now = timezone.now() + timedelta(hours=47)
    api_key = os.environ.get("WEATHER_API_KEY")

    games_in_next_forty_seven_hours = lgb_models.Game.objects.filter(
        first_pitch__gt=timezone.now(),
        first_pitch__lte=forty_seven_hours_from_now,
    )

    for game in games_in_next_forty_seven_hours:
        lat, long = location.get_lat_and_long_of_stadium(game)
        start = int(game.first_pitch.timestamp())
        api_url = f"https://api.openweathermap.org/data/4.0/onecall/timeline/1h?lat={lat}&lon={long}&start={start}&cnt=48&appid={api_key}&units=imperial"
        data_dict = weather_daily.get_weather_data_dict(api_url)
        target_hour = round(game.first_pitch.timestamp() / 3600) * 3600
        forecast = next(
            (hour for hour in data_dict["data"] if abs(hour["dt"] - target_hour) < 1800),
            None,
        )
        if forecast is None:
            raise ValueError(f"No hourly weather record returned for {game.first_pitch}")
        game.first_pitch_temp = forecast["temp"]
        game.first_pitch_feels_like = forecast["feels_like"]
        game.first_pitch_wind_speed = forecast["wind_speed"]
        game.first_pitch_wind_angle = wind.convert_wind_direction_to_opposite(forecast["wind_deg"])
        game.first_pitch_wind_gusts = forecast.get("wind_gust")
        game.first_pitch_weather_describe = forecast["weather"][0]["description"]
        game.save()
