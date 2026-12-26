import pytest
from django import urls
from datetime import datetime

from index.tests.fixtures import agents
from index import models as index_models
from accounts.tests.fixtures import logged_user_schwarbs


@pytest.mark.django_db
def test_index_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Live Game Blogs" in response.content.decode()


@pytest.mark.django_db
def test_last_month_is_deleted(admin_client, agents):
    traffic = index_models.TrafficCounter.objects.all()
    initial_count = len(traffic)
    response = admin_client.get(urls.reverse("last_months_traffic"))
    assert response.status_code == 302
    traffic = index_models.TrafficCounter.objects.all()
    after_count = len(traffic)
    assert initial_count - after_count == 1


@pytest.mark.django_db
def test_last_month_is_not_deleted_user_not_logged_in(client, agents):
    traffic = index_models.TrafficCounter.objects.all()
    initial_count = len(traffic)
    response = client.get(urls.reverse("last_months_traffic"))
    assert response.status_code == 302
    traffic = index_models.TrafficCounter.objects.all()
    after_count = len(traffic)
    assert initial_count == after_count


@pytest.mark.django_db
def test_last_month_is_not_deleted_standard_user_logged_in(client, agents, logged_user_schwarbs):
    traffic = index_models.TrafficCounter.objects.all()
    initial_count = len(traffic)
    response = client.get(urls.reverse("last_months_traffic"))
    assert response.status_code == 302
    traffic = index_models.TrafficCounter.objects.all()
    after_count = len(traffic)
    assert initial_count == after_count


@pytest.mark.django_db
def test_index_hit_adds_traffic(client, agents):
    traffic = index_models.TrafficCounter.objects.all()
    initial_count = len(traffic)
    response = client.get("/")
    assert response.status_code == 200
    traffic = index_models.TrafficCounter.objects.all()
    after_count = len(traffic)
    assert after_count - initial_count == 1


@pytest.mark.django_db
def test_base_navigation_has_one_segmented_public_bar(client, agents):
    response = client.get("/")
    content = response.content.decode()

    assert content.count('aria-label="Primary navigation"') == 1
    assert 'aria-label="Section navigation"' not in content
    assert 'class="primary-navigation"' in content
    for label in ("Home", "News", "Live Game Blogs", "Player Tracking", "Conference", "Podcasts"):
        assert f">{label}</a>" in content


@pytest.mark.django_db
def test_index_hit_adds_traffic_for_authenticated_non_editor(
    client, agents, logged_user_schwarbs
):
    traffic = index_models.TrafficCounter.objects.all()
    initial_count = len(traffic)
    response = client.get("/")
    assert response.status_code == 200
    traffic = index_models.TrafficCounter.objects.all()
    after_count = len(traffic)
    assert after_count - initial_count == 1


@pytest.mark.django_db
def test_current_days_traffic_renders(admin_client, agents):
    day = datetime.today().day
    response = admin_client.get(urls.reverse("one_days_traffic", args=[day]))
    assert response.status_code == 200
    assert "47.128.55.115" in response.content.decode()
    assert "AJ Shepard" in response.content.decode()
    assert "iPhone" in response.content.decode()
    assert "Android" in response.content.decode()


@pytest.mark.django_db
def test_current_days_traffic_redirects_without_perms(client, agents, logged_user_schwarbs):
    day = datetime.today().day
    response = client.get(urls.reverse("one_days_traffic", args=[day]))
    assert response.status_code == 302


@pytest.mark.django_db
def test_current_months_traffic_redirects_without_perms(client, agents, logged_user_schwarbs):
    response = client.get(urls.reverse("current_months_traffic"))
    assert response.status_code == 302


@pytest.mark.django_db
def test_current_months_traffic_renders(admin_client, agents):
    response = admin_client.get(urls.reverse("current_months_traffic"))
    assert response.status_code == 200
    assert "Traffic for" in response.content.decode()


@pytest.mark.django_db
def test_current_months_traffic_shows_daily_totals_and_top_25_pages_without_bots(
    admin_client,
):
    today = datetime.today().astimezone()
    for page_number in range(26):
        index_models.TrafficCounter.objects.create(
            page=f"Page {page_number:02}",
            timestamp=today,
            ip="127.0.0.1",
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        )
    index_models.TrafficCounter.objects.create(
        page="Page 00",
        timestamp=today,
        ip="127.0.0.2",
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    )
    index_models.TrafficCounter.objects.create(
        page="Bot-only page",
        timestamp=today,
        ip="47.128.55.115",
        user_agent="Mozilla/5.0 (compatible; Bytespider; spider-feedback@example.com)",
    )

    response = admin_client.get(urls.reverse("current_months_traffic"))

    assert response.status_code == 200
    daily_totals = response.context["daily_totals"]
    assert len(daily_totals) == today.day
    assert daily_totals[-1] == {"day": today.day, "total": 27}
    top_pages = response.context["top_pages"]
    assert len(top_pages) == 25
    assert top_pages[0] == {"page": "Page 00", "total": 2}
    assert all(page["page"] != "Bot-only page" for page in top_pages)
    assert all(page["page"] != "Page 25" for page in top_pages)


@pytest.mark.django_db
def test_current_months_traffic_redirects_not_logged_in(client, agents):
    response = client.get(urls.reverse("current_months_traffic"))
    assert response.status_code == 302


@pytest.mark.django_db
def test_current_months_traffic_asks_for_password_not_logged_in(client, agents):
    response = client.get(urls.reverse("current_months_traffic"), follow=True)
    assert response.status_code == 200
    assert "Traffic Count" not in response.content.decode()
    assert "2024 Transfer Portal" not in response.content.decode()
    assert "Sign In Via Google" in response.content.decode()
