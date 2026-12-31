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
from live_game_blog import models as lgb_models
from live_game_blog.tests.fixtures.stadium_configs import stadium_configs
from live_game_blog.tests.fixtures.stadiums import stadiums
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


@pytest.mark.django_db
def test_pickem_week_card_expands_and_submits_all_picks_in_one_form(
    client, logged_user_schwarbs, teams, stadiums, stadium_configs, monkeypatch
):
    spring_year = year.get_spring_year()
    today = datetime.date(spring_year, 3, 1)
    week_start = datetime.date(spring_year, 3, 5)
    monkeypatch.setattr(
        "conference.views.my_pickem.timezone.localdate",
        lambda: today,
    )
    client.force_login(logged_user_schwarbs)
    conf_models.PickemRegisterAnnual.objects.create(
        user=logged_user_schwarbs,
        spring_year=spring_year,
        display_name="Week Form Tester",
    )
    first_series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        start_date=week_start,
    )
    second_series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.miami_oh,
        start_date=week_start,
    )
    lgb_models.HomeStadium.objects.create(
        team=teams.indiana,
        stadium_config=stadium_configs.bart,
        designate_date=week_start - datetime.timedelta(days=10),
    )

    page_response = client.get(urls.reverse("my_pickem", args=[spring_year]))
    week_card = page_response.content.decode()
    assert "Indiana at Iowa" not in week_card
    assert stadium_configs.bart.photo in week_card

    week_url = urls.reverse(
        "my_pickem_week",
        args=[spring_year, week_start.isoformat()],
    )
    expanded_response = client.get(week_url, HTTP_HX_REQUEST="true")
    assert expanded_response.status_code == 200
    assert expanded_response.content.decode().count("<form") == 1
    assert f'name="pick_{first_series.pk}"' in expanded_response.content.decode()
    assert f'name="pick_{second_series.pk}"' in expanded_response.content.decode()

    submit_response = client.post(
        week_url,
        {
            f"pick_{first_series.pk}": teams.indiana.pk,
            f"pick_{second_series.pk}": teams.miami_oh.pk,
        },
        HTTP_HX_REQUEST="true",
    )
    assert submit_response.status_code == 200
    assert conf_models.Pick.objects.get(
        user=logged_user_schwarbs,
        series=first_series,
    ).pick == teams.indiana
    assert conf_models.Pick.objects.get(
        user=logged_user_schwarbs,
        series=second_series,
    ).pick == teams.miami_oh


@pytest.mark.django_db
def test_in_progress_pickem_series_shows_live_score_and_highlights_current_pick(
    client, logged_user_schwarbs, teams, monkeypatch
):
    spring_year = year.get_spring_year()
    today = datetime.date(spring_year, 3, 5)
    monkeypatch.setattr(
        "conference.views.my_pickem.timezone.localdate",
        lambda: today,
    )
    client.force_login(logged_user_schwarbs)
    conf_models.PickemRegisterAnnual.objects.create(
        user=logged_user_schwarbs,
        spring_year=spring_year,
        display_name="Live Pick Tester",
    )
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        home_wins=1,
        away_wins=0,
        start_date=today,
    )
    conf_models.Pick.objects.create(
        user=logged_user_schwarbs,
        series=series,
        pick=teams.indiana,
        result="Incomplete",
    )

    response = client.get(
        urls.reverse(
            "my_pickem_week",
            args=[spring_year, today.isoformat()],
        ),
        HTTP_HX_REQUEST="true",
    )

    content = response.content.decode()
    assert response.status_code == 200
    assert "pickem-result-team--picked" in content
    assert "pickem-result-team--leading" in content
    assert "pick_" not in content
    assert "1" in content
    assert "0" in content


