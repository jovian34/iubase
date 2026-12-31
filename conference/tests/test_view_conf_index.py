import pytest
from bs4 import BeautifulSoup
from urllib.parse import parse_qs, urlsplit

from django import shortcuts, urls
from accounts.tests.fixtures import logged_user_schwarbs, user_not_logged_in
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
def test_conf_index_links_are_in_an_image_card(client):
    response = client.get(urls.reverse("conf_index"))
    page = BeautifulSoup(response.content, "html.parser")
    cards = page.select("article.conference-index-card")

    assert response.status_code == 200
    assert len(cards) == 1
    card = cards[0]
    image = card.select_one("img.conference-index-card-image")
    assert image is not None
    assert image.find_next_sibling("div", class_="conference-index-links") is not None
    assert len(card.select(".conference-index-links a")) == 5


@pytest.mark.django_db
def test_conf_index_pickem_link_sends_anonymous_user_to_login_then_my_pickem(client):
    response = client.get(urls.reverse("conf_index"))

    assert (
        f'/accounts/google/login/?next=%2Fconference%2Fmy_pickem%2F{year.get_spring_year()}%2F'
        in response.content.decode()
    )


@pytest.mark.django_db
def test_registered_user_reaches_my_pickem_after_anonymous_login_link(
    client, user_not_logged_in
):
    spring_year = year.get_spring_year()
    conf_models.PickemRegisterAnnual.objects.create(
        user=user_not_logged_in,
        spring_year=spring_year,
        display_name="Returning Fan",
    )

    response = client.get(urls.reverse("conf_index"))
    login_url = response.context["pickem_url"]
    assert urlsplit(login_url).path == "/accounts/google/login/"
    return_url = parse_qs(urlsplit(login_url).query)["next"][0]
    assert return_url == urls.reverse("my_pickem", args=[spring_year])

    client.force_login(user_not_logged_in)
    response = client.get(return_url)
    assert response.status_code == 200
    assert "conference/my_pickem.html" in [template.name for template in response.templates]


@pytest.mark.django_db
def test_unregistered_user_reaches_registration_after_anonymous_login_link(
    client, user_not_logged_in
):
    spring_year = year.get_spring_year()
    response = client.get(urls.reverse("conf_index"))
    login_url = response.context["pickem_url"]
    assert urlsplit(login_url).path == "/accounts/google/login/"
    return_url = parse_qs(urlsplit(login_url).query)["next"][0]
    assert return_url == urls.reverse("my_pickem", args=[spring_year])

    client.force_login(user_not_logged_in)
    response = client.get(return_url)
    assert response.status_code == 302
    assert response.url == urls.reverse("pickem_register", args=[spring_year])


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
