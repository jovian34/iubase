from io import BytesIO

from html import unescape

import pytest

from django import urls
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from accounts.tests.fixtures import logged_user_schwarbs, user_not_logged_in
from conference import models as conf_models
from conference import forms as conf_forms
from conference.tests.fixtures.conferences import conferences
from conference.tests.fixtures.conf_teams import conf_teams
from conference.logic import year
from conference.tests.fixtures.conf_series_current import conf_series_current
from live_game_blog.tests.fixtures.teams import teams


@pytest.mark.django_db
def test_pickem_register_redirects_not_logged_in(client, user_not_logged_in):
    response = client.get(urls.reverse("pickem_register", args=[year.get_this_year()]))
    assert response.status_code == 302


@pytest.mark.django_db
def test_pickem_register_renders_template(
    client, logged_user_schwarbs, conferences, conf_teams
):
    spring_year = year.get_spring_year()
    response = client.get(urls.reverse("pickem_register", args=[spring_year]))
    assert response.status_code == 200
    assert f"Register for {spring_year} iubase.com B1G Pick'em" in unescape(
        response.content.decode()
    )


@pytest.mark.django_db
def test_pickem_register_post_creates_annual_registration(
    client, logged_user_schwarbs, teams, conferences, conf_teams, conf_series_current
):
    client.force_login(logged_user_schwarbs)
    spring_year = year.get_spring_year()

    response = client.post(
        urls.reverse("pickem_register", args=[spring_year]),
        {
            "display_name": "Hoosier Fan",
            "favorite_team": teams.indiana.pk,
            "agree_to_terms": "on",
        },
    )

    registration = conf_models.PickemRegisterAnnual.objects.get(
        user=logged_user_schwarbs,
        spring_year=spring_year,
    )
    assert registration.display_name == "Hoosier Fan"
    assert registration.favorite_team == teams.indiana
    assert response.status_code == 302


@pytest.mark.django_db
def test_pickem_register_post_saves_optional_thumbnail(
    client, logged_user_schwarbs, teams, conferences, conf_teams, conf_series_current
):
    client.force_login(logged_user_schwarbs)
    spring_year = year.get_spring_year()
    image = Image.new("RGB", (1, 1), color="red")
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    thumbnail = SimpleUploadedFile(
        "fan.png", image_bytes.getvalue(), content_type="image/png"
    )

    response = client.post(
        urls.reverse("pickem_register", args=[spring_year]),
        {
            "display_name": "Hoosier Fan",
            "favorite_team": teams.indiana.pk,
            "agree_to_terms": "on",
            "thumbnail": thumbnail,
        },
    )

    registration = conf_models.PickemRegisterAnnual.objects.get(
        user=logged_user_schwarbs,
        spring_year=spring_year,
    )
    assert registration.thumbnail.name.endswith(".png")
    assert response.status_code == 302


@pytest.mark.django_db
def test_favorite_team_choices_only_include_teams_in_current_season_schedule(
    teams, conferences, conf_teams, conf_series_current
):
    form = conf_forms.PickemRegistrationForm(spring_year=year.get_spring_year())

    favorite_team_ids = set(
        form.fields["favorite_team"].queryset.values_list("pk", flat=True)
    )

    assert teams.indiana.pk in favorite_team_ids
    assert teams.chicago.pk not in favorite_team_ids


@pytest.mark.django_db
def test_current_b1g_team_can_be_selected_before_series_schedule_is_entered(
    teams, conferences, conf_teams
):
    form = conf_forms.PickemRegistrationForm(spring_year=year.get_spring_year())

    assert teams.indiana in form.fields["favorite_team"].queryset


@pytest.mark.django_db
def test_registration_display_name_is_a_single_line_field(
    conferences, conf_teams
):
    form = conf_forms.PickemRegistrationForm(spring_year=year.get_spring_year())

    assert form.fields["display_name"].widget.__class__.__name__ == "TextInput"
    assert form.fields["display_name"].max_length == 40


@pytest.mark.django_db
def test_registration_requires_accepting_terms_and_discloses_public_picks(
    client, logged_user_schwarbs, teams, conferences, conf_teams, conf_series_current
):
    spring_year = year.get_spring_year()
    client.force_login(logged_user_schwarbs)

    get_response = client.get(urls.reverse("pickem_register", args=[spring_year]))
    terms_text = unescape(get_response.content.decode())
    assert "Picks and results will be made public" in terms_text
    assert "mentioned on the Talking Hoosier Baseball podcast" in terms_text

    response = client.post(
        urls.reverse("pickem_register", args=[spring_year]),
        {
            "display_name": "Hoosier Fan",
            "favorite_team": teams.indiana.pk,
        },
    )

    assert response.status_code == 200
    assert not conf_models.PickemRegisterAnnual.objects.filter(
        user=logged_user_schwarbs,
        spring_year=spring_year,
    ).exists()
