import datetime
from io import BytesIO

import pytest

from django import urls
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from accounts.tests.fixtures import (
    logged_user_schwarbs,
    staff_cass,
    staff_chris,
    staff_josh,
    superuser_houston,
)
from conference import models as conf_models
from conference.logic import year
from conference.tests.fixtures.conferences import conferences
from conference.tests.fixtures.conf_teams import conf_teams
from conference.tests.fixtures.pick_reg_annual import pick_reg_annual
from live_game_blog.tests.fixtures.teams import teams


@pytest.mark.django_db
def test_week_picks_are_revealed_when_every_series_is_locked(
    client,
    logged_user_schwarbs,
    pick_reg_annual,
    teams,
    conferences,
    conf_teams,
):
    series_start = datetime.date.today()
    first_series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=series_start,
    )
    second_series = conf_models.ConfSeries.objects.create(
        home_team=teams.mich,
        away_team=teams.osu,
        start_date=series_start,
    )
    conf_models.Pick.objects.create(
        user=logged_user_schwarbs,
        series=first_series,
        pick=teams.indiana,
        result="Correct",
    )
    conf_models.Pick.objects.create(
        user=logged_user_schwarbs,
        series=second_series,
        pick=teams.mich,
    )

    response = client.get(urls.reverse("pickem_index", args=[year.get_this_year()]))

    assert f"Week of {series_start:%B} {series_start.day}, {series_start.year}" in response.content.decode()
    assert "Iowa at Indiana — Indiana" in response.content.decode()
    assert "Correct" in response.content.decode()


@pytest.mark.django_db
def test_week_picks_stay_hidden_while_any_series_is_unlocked(
    client,
    logged_user_schwarbs,
    pick_reg_annual,
    teams,
    conferences,
    conf_teams,
    monkeypatch,
):
    today = datetime.date(2026, 4, 5)
    monkeypatch.setattr("conference.views.pickem_index.timezone.localdate", lambda: today)
    locked_series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=today + datetime.timedelta(days=1),
    )
    unlocked_series = conf_models.ConfSeries.objects.create(
        home_team=teams.mich,
        away_team=teams.osu,
        start_date=today + datetime.timedelta(days=1),
    )
    conf_models.Pick.objects.create(
        user=logged_user_schwarbs,
        series=locked_series,
        pick=teams.indiana,
    )
    conf_models.Pick.objects.create(
        user=logged_user_schwarbs,
        series=unlocked_series,
        pick=teams.mich,
    )

    response = client.get(urls.reverse("pickem_index", args=[year.get_this_year()]))

    assert "Iowa at Indiana — Indiana" not in response.content.decode()


@pytest.mark.django_db
def test_pickem_index_shows_podcast_and_public_leaderboards(
    client,
    logged_user_schwarbs,
    pick_reg_annual,
    teams,
    conferences,
    conf_teams,
):
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=datetime.date.today(),
    )
    conf_models.Pick.objects.create(
        user=pick_reg_annual.josh.user,
        series=series,
        pick=teams.iowa,
        result="Wrong",
    )
    conf_models.Pick.objects.create(
        user=logged_user_schwarbs,
        series=series,
        pick=teams.indiana,
        result="Correct",
    )

    response = client.get(urls.reverse("pickem_index", args=[year.get_this_year()]))
    content = response.content.decode()

    assert "The Founder" in content
    assert "Schwarbomb" in content
    assert "1–0" in content
    assert "0–1" in content
    public_board = content.split("Public Leaderboard", 1)[1]
    assert public_board.index("Schwarbomb: 1–0") < public_board.index("The Founder: 0–1")


@pytest.mark.django_db
def test_leaderboards_show_numeric_rank_thumbnails_and_public_favorite_logo(
    client,
    logged_user_schwarbs,
    pick_reg_annual,
    teams,
    conferences,
    conf_teams,
):
    registrations = (pick_reg_annual.josh, pick_reg_annual.schwarbs)
    for registration in registrations:
        image = Image.new("RGB", (1, 1), color="red")
        image_bytes = BytesIO()
        image.save(image_bytes, format="PNG")
        registration.thumbnail = SimpleUploadedFile(
            f"{registration.user.username}.png",
            image_bytes.getvalue(),
            content_type="image/png",
        )
        registration.favorite_team = teams.indiana
        registration.save()

    response = client.get(urls.reverse("pickem_index", args=[year.get_this_year()]))
    content = response.content.decode()

    assert 'class="leaderboard-rank">1</span>' in content
    assert content.count("leaderboard-thumbnail") >= 3
    assert content.count(teams.indiana.logo) >= 2


@pytest.mark.django_db
def test_public_leaderboard_tied_records_share_rank_and_skip_next_rank(
    client,
    logged_user_schwarbs,
    staff_josh,
    staff_chris,
    teams,
):
    spring_year = year.get_this_year()
    participants = [
        (staff_josh, "Josh Picks", "Correct", teams.indiana),
        (staff_chris, "Chris Picks", "Correct", teams.indiana),
        (logged_user_schwarbs, "Schwarbs Picks", "Wrong", teams.iowa),
    ]
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=datetime.date.today(),
    )
    for user, display_name, result, picked_team in participants:
        conf_models.PickemRegisterAnnual.objects.create(
            user=user,
            spring_year=spring_year,
            display_name=display_name,
        )
        conf_models.Pick.objects.create(
            user=user,
            series=series,
            pick=picked_team,
            result=result,
        )

    response = client.get(urls.reverse("pickem_index", args=[spring_year]))
    public_board = response.content.decode().split("Public Leaderboard", 1)[1]

    assert public_board.count('class="leaderboard-rank">1</span>') == 2
    assert 'class="leaderboard-rank">3</span>' in public_board
