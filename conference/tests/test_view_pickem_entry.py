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
from live_game_blog.tests.fixtures.teams import teams


@pytest.mark.django_db
def test_user_can_submit_series_pick_day_before_series_starts(
    client, logged_user_schwarbs, pick_reg_annual, teams, monkeypatch
):
    client.force_login(logged_user_schwarbs)
    spring_year = year.get_this_year()
    today = datetime.date(spring_year, 3, 1)
    monkeypatch.setattr(
        "conference.views.my_pickem.timezone.localdate",
        lambda: today,
    )
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=today + datetime.timedelta(days=1),
    )

    response = client.post(
        urls.reverse("my_pickem", args=[spring_year]),
        {
            "series": series.pk,
            "pick": teams.indiana.pk,
        },
    )

    saved_pick = conf_models.Pick.objects.get(
        user=logged_user_schwarbs,
        series=series,
    )
    assert saved_pick.pick == teams.indiana
    assert response.status_code == 302


@pytest.mark.django_db
def test_my_pickem_groups_series_under_schedule_week_heading(
    client, logged_user_schwarbs, teams
):
    spring_year = year.get_spring_year()
    conf_models.PickemRegisterAnnual.objects.create(
        user=logged_user_schwarbs,
        spring_year=spring_year,
        display_name="Hoosier Fan",
    )
    conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=datetime.date(spring_year, 3, 5),
    )

    response = client.get(urls.reverse("my_pickem", args=[spring_year]))

    assert f"Week of March 5, {spring_year}" in response.content.decode()


