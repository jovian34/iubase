from io import BytesIO
from html import unescape

import pytest

from django import urls
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from conference.logic import year
from live_game_blog.tests.fixtures.teams import teams

from accounts.tests.fixtures import staff_josh, staff_chris, staff_cass, superuser_houston, logged_user_schwarbs, user_not_logged_in, random_guy
from conference.tests.fixtures.pick_reg_annual import pick_reg_annual


@pytest.mark.django_db
def test_pickem_my_pickem_redirects_not_logged_in(client, user_not_logged_in):
    response = client.get(urls.reverse("my_pickem", args=[year.get_this_year()]))
    assert response.status_code == 302


@pytest.mark.django_db
def test_pickem_my_pickem_redirects_and_asks_for_google_login_not_logged_in(client, user_not_logged_in):
    response = client.get(
        urls.reverse("my_pickem", args=[year.get_this_year()]),
        follow=True,
    )
    assert response.status_code == 200
    assert "Sign In Via Google" in response.content.decode()


@pytest.mark.django_db
def test_pickem_my_pickem_renders_template(client, staff_josh, pick_reg_annual):
    response = client.get(urls.reverse("my_pickem", args=[year.get_this_year()]))
    assert response.status_code == 200


@pytest.mark.django_db
def test_pickem_my_pickem_forwards_to_register_if_not_registered(client, random_guy):
    spring_year = year.get_this_year()
    response = client.get(urls.reverse("my_pickem", args=[spring_year]))
    assert response.status_code == 302
    assert response.url == urls.reverse("pickem_register", args=[spring_year])


@pytest.mark.django_db
def test_my_pickem_shows_registered_thumbnail_in_header(
    client, staff_josh, pick_reg_annual, teams
):
    client.force_login(staff_josh)
    registration = pick_reg_annual.josh
    image = Image.new("RGB", (1, 1), color="red")
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    registration.thumbnail = SimpleUploadedFile(
        "host.png", image_bytes.getvalue(), content_type="image/png"
    )
    registration.favorite_team = teams.indiana
    registration.save()

    response = client.get(urls.reverse("my_pickem", args=[year.get_this_year()]))
    content = unescape(response.content.decode())

    assert "pickem-registration-thumbnail" in content
    assert registration.thumbnail.url in content
    assert registration.display_name in content
    assert teams.indiana.logo in content


@pytest.mark.django_db
def test_my_pickem_links_to_contest_home(
    client, staff_josh, pick_reg_annual
):
    client.force_login(staff_josh)
    spring_year = year.get_this_year()

    response = client.get(urls.reverse("my_pickem", args=[spring_year]))

    assert f'href="/conference/pickem_index/{spring_year}/"' in response.content.decode()
