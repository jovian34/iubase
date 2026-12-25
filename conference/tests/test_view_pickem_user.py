import datetime

import pytest

from django import urls

from accounts.tests.fixtures import (
    logged_user_schwarbs,
    staff_cass,
    staff_chris,
    staff_josh,
    superuser_houston,
)
from conference import models as conf_models
from conference.logic import year
from conference.tests.fixtures.pick_reg_annual import pick_reg_annual
from index import models as index_models
from live_game_blog.tests.fixtures.teams import teams


@pytest.mark.django_db
def test_pickem_user_page_shows_revealed_picks_without_edit_controls(
    client, pick_reg_annual, teams
):
    spring_year = year.get_this_year()
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=datetime.date.today(),
    )
    conf_models.Pick.objects.create(
        user=pick_reg_annual.josh.user,
        series=series,
        pick=teams.indiana,
        result="Correct",
    )

    response = client.get(
        urls.reverse("pickem_user", args=[spring_year, pick_reg_annual.josh.user_id])
    )
    content = response.content.decode()

    assert response.status_code == 200
    assert "The Founder" in content
    assert "Iowa at Indiana — Indiana" in content
    assert "Save pick" not in content


@pytest.mark.django_db
def test_pickem_user_page_hides_pick_until_series_start_date(
    client, pick_reg_annual, teams
):
    spring_year = year.get_this_year()
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=datetime.date.today() + datetime.timedelta(days=1),
    )
    conf_models.Pick.objects.create(
        user=pick_reg_annual.josh.user,
        series=series,
        pick=teams.indiana,
        result="Correct",
    )

    response = client.get(
        urls.reverse("pickem_user", args=[spring_year, pick_reg_annual.josh.user_id])
    )

    assert response.status_code == 200
    assert "Iowa at Indiana — Indiana" not in response.content.decode()


@pytest.mark.django_db
def test_pickem_user_page_is_counted_in_site_traffic(
    client, pick_reg_annual
):
    spring_year = year.get_this_year()
    page_title = f"The Founder's {spring_year} Pick'em"

    response = client.get(
        urls.reverse("pickem_user", args=[spring_year, pick_reg_annual.josh.user_id])
    )

    assert response.status_code == 200
    assert index_models.TrafficCounter.objects.filter(page=page_title).exists()
