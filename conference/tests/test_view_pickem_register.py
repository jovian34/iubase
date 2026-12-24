from io import BytesIO

import pytest

from django import urls
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from accounts.tests.fixtures import logged_user_schwarbs, user_not_logged_in
from conference import models as conf_models
from conference.tests.fixtures.conferences import conferences
from conference.tests.fixtures.conf_teams import conf_teams
from conference.logic import year
from live_game_blog.tests.fixtures.teams import teams


@pytest.mark.django_db
def test_pickem_register_redirects_not_logged_in(client, user_not_logged_in):
    response = client.get(urls.reverse("pickem_register", args=[year.get_this_year()]))
    assert response.status_code == 302


@pytest.mark.django_db
def test_pickem_register_renders_template(
    client, logged_user_schwarbs, conferences, conf_teams
):
    response = client.get(urls.reverse("pickem_register", args=[year.get_this_year()]))
    assert response.status_code == 200


@pytest.mark.django_db
def test_pickem_register_post_creates_annual_registration(
    client, logged_user_schwarbs, teams, conferences, conf_teams
):
    client.force_login(logged_user_schwarbs)

    response = client.post(
        urls.reverse("pickem_register", args=[year.get_this_year()]),
        {
            "display_name": "Hoosier Fan",
            "favorite_team": teams.indiana.pk,
        },
    )

    registration = conf_models.PickemRegisterAnnual.objects.get(
        user=logged_user_schwarbs,
        spring_year=year.get_this_year(),
    )
    assert registration.display_name == "Hoosier Fan"
    assert registration.favorite_team == teams.indiana
    assert response.status_code == 302


@pytest.mark.django_db
def test_pickem_register_post_saves_optional_thumbnail(
    client, logged_user_schwarbs, teams, conferences, conf_teams
):
    client.force_login(logged_user_schwarbs)
    image = Image.new("RGB", (1, 1), color="red")
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    thumbnail = SimpleUploadedFile(
        "fan.png", image_bytes.getvalue(), content_type="image/png"
    )

    response = client.post(
        urls.reverse("pickem_register", args=[year.get_this_year()]),
        {
            "display_name": "Hoosier Fan",
            "favorite_team": teams.indiana.pk,
            "thumbnail": thumbnail,
        },
    )

    registration = conf_models.PickemRegisterAnnual.objects.get(
        user=logged_user_schwarbs,
        spring_year=year.get_this_year(),
    )
    assert registration.thumbnail.name.endswith(".png")
    assert response.status_code == 302
