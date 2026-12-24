import pytest
import datetime

from django import urls
from conference.logic import year


@pytest.mark.django_db
def test_picks_index_page_renders(client):
    response = client.get(urls.reverse("pickem_index", args=[datetime.date.today().year]))
    assert response.status_code == 200
    assert f"{datetime.date.today().year} B1G Series Pick&#x27;em Home" in response.content.decode()


@pytest.mark.django_db
def test_pickem_index_without_year_uses_current_spring_year(client):
    response = client.get(urls.reverse("pickem_index"))

    assert response.status_code == 200
    assert f"{year.get_spring_year()} B1G Series Pick&#x27;em Home" in response.content.decode()
