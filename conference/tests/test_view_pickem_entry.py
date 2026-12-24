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
    client, logged_user_schwarbs, pick_reg_annual, teams
):
    client.force_login(logged_user_schwarbs)
    spring_year = year.get_this_year()
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=datetime.date.today() + datetime.timedelta(days=1),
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
