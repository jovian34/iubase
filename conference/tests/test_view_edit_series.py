import pytest

from django import urls

from conference.tests.fixtures.conferences import conferences
from conference.tests.fixtures.conf_teams import conf_teams
from conference.tests.fixtures.conf_series_current import conf_series_current
from live_game_blog.tests.fixtures.teams import teams


@pytest.mark.django_db
def test_edit_series_htmx_request_renders_team_and_win_fields(
    admin_client, conferences, conf_teams, conf_series_current
):
    series = conf_series_current.iu_iowa

    response = admin_client.get(
        urls.reverse("edit_series", args=[series.pk]),
        HTTP_HX_REQUEST="true",
    )

    assert response.status_code == 200
    assert 'name="home_team"' in response.content.decode()
    assert 'name="away_team"' in response.content.decode()
    assert 'name="home_wins"' in response.content.decode()
    assert 'name="away_wins"' in response.content.decode()
    assert 'name="start_date"' in response.content.decode()
    assert "3.0" in response.content.decode()
    assert "0.5" in response.content.decode()
