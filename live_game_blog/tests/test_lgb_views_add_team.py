import pytest

from django.urls import reverse
from live_game_blog.tests.fixtures.games import logged_user_schwarbs
from live_game_blog.tests.fixtures.form_data import forms
from live_game_blog.tests.fixtures.teams import teams
from live_game_blog.tests.fixtures.stadiums import stadiums
from live_game_blog.tests.fixtures.stadium_configs import stadium_configs
from conference.tests.fixtures.conferences import conferences
from conference import models as conf_models
from live_game_blog import models as lgb_models


@pytest.mark.django_db
def test_add_team_get_renders_form(admin_client,):
    response = admin_client.get(reverse("add_team"))
    assert response.status_code == 200
    assert "URL for the team" in response.content.decode()
    assert "Add Team" in response.content.decode()
    assert "Current Conference" in response.content.decode()
    assert "Abbreviation" in response.content.decode()


@pytest.mark.django_db
def test_add_team_get_forbidden_with_no_add_perms(client, logged_user_schwarbs):
    response = client.get(reverse("add_team"))
    assert response.status_code == 403


@pytest.mark.django_db
def test_add_team_and_verify_redirect_to_add_stadium_for_team(
    admin_client, forms, conferences
):
    response = admin_client.post(
        reverse("add_team"),
        forms.pfw,
        follow=True,
    )
    assert response.status_code == 200
    assert "Add Home Stadium Data for Purdue F" in response.content.decode()


@pytest.mark.django_db
def test_add_team_and_confirm_team_is_selectable_for_add_game(
    admin_client, forms, conferences
):
    response = admin_client.post(
        reverse("add_team"),
        forms.pfw,
    )
    assert response.status_code == 302
    response = admin_client.get(reverse("add_game"))
    assert "Purdue Ft. Wayne" in response.content.decode()


@pytest.mark.django_db
def test_add_team_and_confirm_conference_team_saved(
    admin_client, forms, conferences
):
    response = admin_client.post(
        reverse("add_team"),
        forms.pfw,
    )
    assert response.status_code == 302
    pfw_hor = conf_models.ConfTeam.objects.last()
    assert pfw_hor.team.team_name == "Purdue Ft. Wayne"
    assert pfw_hor.conference.abbrev == "HOR"


@pytest.mark.django_db
def test_add_team_saves_team_abbreviation(admin_client, forms, conferences):
    team_data = {**forms.pfw, "abbreviation": "PFW"}

    response = admin_client.post(reverse("add_team"), team_data)

    assert response.status_code == 302
    assert lgb_models.Team.objects.get(team_name="Purdue Ft. Wayne").abbreviation == "PFW"


@pytest.mark.django_db
def test_bulk_team_abbreviation_editor_lists_existing_teams(admin_client, teams):
    response = admin_client.get(reverse("edit_team_abbreviations"))

    assert response.status_code == 200
    assert "Indiana" in response.content.decode()
    assert "Coastal Carolina" in response.content.decode()
    assert "abbreviation" in response.content.decode()


@pytest.mark.django_db
def test_bulk_team_abbreviation_editor_saves_all_teams_in_one_post(
    admin_client, teams
):
    response = admin_client.post(
        reverse("edit_team_abbreviations"),
        {
            "teams-TOTAL_FORMS": "2",
            "teams-INITIAL_FORMS": "2",
            "teams-MIN_NUM_FORMS": "0",
            "teams-MAX_NUM_FORMS": "1000",
            "teams-0-id": str(teams.indiana.pk),
            "teams-0-team_name": "Indiana",
            "teams-0-abbreviation": "IU",
            "teams-1-id": str(teams.duke.pk),
            "teams-1-team_name": "Duke",
            "teams-1-abbreviation": "DUKE",
        },
        follow=True,
    )

    assert response.status_code == 200
    teams.indiana.refresh_from_db()
    teams.duke.refresh_from_db()
    assert teams.indiana.abbreviation == "IU"
    assert teams.duke.abbreviation == "DUKE"


@pytest.mark.django_db
def test_bulk_team_abbreviation_editor_requires_permission(
    client, teams, logged_user_schwarbs
):
    response = client.get(reverse("edit_team_abbreviations"))

    assert response.status_code == 403


@pytest.mark.django_db
def test_add_team_post_redirects_and_asks_for_login_when_not_logged_in(client, forms):
    response = client.post(
        reverse("add_team"),
        forms.pfw,
    )
    assert response.status_code == 302
    response = client.post(
        reverse("add_team"),
        forms.pfw,
        follow=True,
    )
    assert response.status_code == 200
    assert "Sign In Via Google" in response.content.decode()


@pytest.mark.django_db
def test_add_team_post_forbidden_without_perms(client, forms, logged_user_schwarbs):
    response = client.post(
        reverse("add_team"),
        forms.pfw,
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_invalid_add_team_post_redirects_without_creating_team(
    admin_client,
    forms,
    conferences,
):
    invalid_team = {
        **forms.pfw,
        "joined": "1700",
    }

    response = admin_client.post(reverse("add_team"), invalid_team)

    assert response.status_code == 302
    assert response.url == reverse("games")
    assert not lgb_models.Team.objects.filter(
        team_name="Purdue Ft. Wayne"
    ).exists()
    assert not conf_models.ConfTeam.objects.filter(
        team__team_name="Purdue Ft. Wayne"
    ).exists()


@pytest.mark.django_db
def test_add_game_page_renders_add_team_if_staff(
    admin_client
):
    response = admin_client.get(reverse("add_game"))
    assert response.status_code == 200
    assert "Add team" in response.content.decode()
