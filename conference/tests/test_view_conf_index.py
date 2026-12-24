import pytest

from django import shortcuts, urls
from accounts.tests.fixtures import logged_user_schwarbs
from conference import models as conf_models
from conference.logic import year


@pytest.mark.django_db
def test_conf_index_renders(client):
    response = client.get(urls.reverse("conf_index"))
    assert response.status_code == 200
    assert "Conference Apps" in response.content.decode()
    assert f"{year.get_spring_year()} B1G Conference Schedule" in response.content.decode()
    assert f"conference/schedule/{year.get_spring_year()}/" in response.content.decode()
    assert f"{year.get_spring_year()} B1G Conference Members" in response.content.decode()
    assert f"conference/members/B1G/{year.get_spring_year()}/" in response.content.decode()


@pytest.mark.django_db
def test_conf_index_pickem_link_sends_anonymous_user_to_login_then_register(client):
    response = client.get(urls.reverse("conf_index"))

    assert (
        f'/accounts/google/login/?next=%2Fconference%2Fpickem_register%2F{year.get_spring_year()}%2F'
        in response.content.decode()
    )


@pytest.mark.django_db
def test_conf_index_pickem_link_sends_logged_in_unregistered_user_to_register(
    client, logged_user_schwarbs
):
    response = client.get(urls.reverse("conf_index"))
    content = response.content.decode()

    assert f' href="/conference/pickem_register/{year.get_spring_year()}/"' in content
    assert f' href="/conference/my_pickem/{year.get_spring_year()}/"' not in content


@pytest.mark.django_db
def test_conf_index_pickem_link_sends_registered_user_to_my_pickem(
    client, logged_user_schwarbs
):
    spring_year = year.get_spring_year()
    conf_models.PickemRegisterAnnual.objects.create(
        user=logged_user_schwarbs,
        spring_year=spring_year,
        display_name="Hoosier Fan",
    )

    response = client.get(urls.reverse("conf_index"))
    content = response.content.decode()

    assert f' href="/conference/my_pickem/{spring_year}/"' in content
    assert f' href="/conference/pickem_register/{spring_year}/"' not in content
