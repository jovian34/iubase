import pytest
import os
from django.urls import reverse
from index import models as index_models


@pytest.mark.django_db
def test_homepage_renders_at_the_site_root(client):
    response = client.get("")
    assert response.status_code == 200


@pytest.mark.django_db
def test_homepage_links_to_news_and_existing_apps(client):
    response = client.get("")
    assert response.status_code == 200
    for route_name in (
        "news:index",
        "games",
        "pt_index",
        "conf_index",
    ):
        assert f'href="{reverse(route_name)}"'.encode() in response.content


@pytest.mark.django_db
def test_shared_footer_links_to_news_and_about_on_multiple_pages(client):
    for path in ("/", reverse("news:index"), reverse("about")):
        response = client.get(path)
        assert response.status_code == 200
        footer = response.content.split(b"<footer>", 1)[1].split(b"</footer>", 1)[0]
        assert b'<a href="/news/">Browse all news</a>' in footer
        assert b'<a href="/about/">About IUBase</a>' in footer


def test_robot_dot_txt_renders(client):
    response = client.get("/robots.txt")
    assert "Perplexity-User" in str(response.content)
    assert response.status_code == 200
    assert response["content-type"] == "text/plain"


@pytest.mark.django_db
def test_django_admin_renders(admin_client):
    response = admin_client.get(f"/{os.getenv('ADMIN_WORD')}/")
    assert response.status_code == 200


@pytest.mark.django_db
def test_save_traffic_data_stores_fw_ip(client):
    response = client.get(
        "",
        follow=True,
        HTTP_X_FORWARDED_FOR="82.83.85.88",
    )
    assert response.status_code == 200
    last_traffic = index_models.TrafficCounter.objects.last()
    assert last_traffic.ip == "82.83.85.88"
