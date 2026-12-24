import pytest
import datetime
from types import SimpleNamespace
from django import urls
from django.db.models import Q

from live_game_blog.tests.fixtures.teams import teams
from conference.tests.fixtures.conferences import conferences
from conference.tests.fixtures.conf_teams import conf_teams
from conference.tests.fixtures.conf_series_current import conf_series_current

from conference.logic import year
from conference import models as conf_models



@pytest.mark.django_db
def test_current_year_b1g_schedule_renders(client, teams, conferences, conf_teams, conf_series_current):
    series = conf_models.ConfSeries.objects.filter(start_date=datetime.date(year.get_spring_year(),3,7))[0]
    response = client.get(urls.reverse("conf_schedule", args=[year.get_spring_year()]))
    assert response.status_code == 200
    assert f"{year.get_spring_year()} B1G Schedule" in response.content.decode()
    assert f"Week 1 starting" in response.content.decode()
    assert f"{series.start_date:%A}, March 7:" in response.content.decode()
    assert "https://web2.ncaa.org/ncaa_style/img/All_Logos/sm/110.gif" in response.content.decode()


@pytest.mark.django_db
def test_current_year_b1g_schedule_renders_in_correct_order(client, teams, conferences, conf_teams, conf_series_current):
    response = client.get(urls.reverse("conf_schedule", args=[year.get_spring_year()]))
    assert response.status_code == 200
    output = response.content.decode()
    w1 = output.find("Week 1")
    w2 = output.find("Week 2")
    assert w1 < w2


@pytest.mark.django_db
def test_week_two_conf_sched_renders(client, teams, conferences, conf_teams, conf_series_current):
    series = conf_models.ConfSeries.objects.all().filter(
        Q(start_date=datetime.date(year.get_spring_year(),3,14)) &
        Q(home_team=teams.iowa)
    )
    response = client.get(urls.reverse(
        "conf_schedule_week",
        kwargs = { 
            "spring_year": year.get_spring_year(),
            "month": 3,
            "day": 14,
        }
    ))
    assert response.status_code == 200


@pytest.mark.django_db
def test_empty_schedule_shows_add_series_link_to_user_with_permission(admin_client):
    spring_year = year.get_spring_year()
    response = admin_client.get(urls.reverse("conf_schedule", args=[spring_year]))

    assert f'/conference/add_series/{spring_year}/' in response.content.decode()


@pytest.mark.django_db
def test_future_series_hides_recorded_wins_until_start_date(
    client, teams, conferences, conf_teams, monkeypatch
):
    current_date = datetime.date(2027, 3, 6)
    next_date = datetime.date(2027, 3, 7)
    original_date = datetime.date

    class FixedDate(original_date):
        @classmethod
        def today(cls):
            return current_date

    monkeypatch.setattr(
        "conference.views.conf_schedule.datetime",
        SimpleNamespace(date=FixedDate),
    )
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        home_wins=1,
        away_wins=2,
        start_date=next_date,
    )

    response = client.get(urls.reverse("conf_schedule", args=[series.start_date.year]))

    assert 'class="at-symbol">2</span>' not in response.content.decode()
    assert 'class="at-symbol">1</span>' not in response.content.decode()


@pytest.mark.django_db
def test_series_scores_show_on_start_date(
    client, teams, conferences, conf_teams, monkeypatch
):
    current_date = datetime.date(2027, 3, 7)
    original_date = datetime.date

    class FixedDate(original_date):
        @classmethod
        def today(cls):
            return current_date

    monkeypatch.setattr(
        "conference.views.conf_schedule.datetime",
        SimpleNamespace(date=FixedDate),
    )
    series = conf_models.ConfSeries.objects.create(
        home_team=teams.indiana,
        away_team=teams.iowa,
        home_wins=1,
        away_wins=2,
        start_date=current_date,
    )

    response = client.get(urls.reverse("conf_schedule", args=[series.start_date.year]))

    assert 'class="at-symbol">2</span>' in response.content.decode()
    assert 'class="at-symbol">1</span>' in response.content.decode()
