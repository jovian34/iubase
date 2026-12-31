import pytest
from bs4 import BeautifulSoup
from django.urls import reverse
from datetime import date

from live_game_blog.tests.fixtures.teams import teams
from player_tracking.tests.fixtures.annual_rosters import annual_rosters
from player_tracking.tests.fixtures.players import players
from player_tracking.tests.fixtures.transactions import transactions
from player_tracking.tests.fixtures.prof_org import prof_orgs


this_year = date.today().year
last_year = this_year - 1

def test_manual_url_portal_is_correct():
    manual = f"/player_tracking/portal/{last_year}/"
    reversed = reverse("portal", args=[f"{last_year}"])
    assert manual == reversed   


@pytest.mark.django_db
def test_portal_page_rejects_nonnumeric_year(client):
    response = client.get("/player_tracking/portal/not-a-year/")
    assert response.status_code == 404


@pytest.mark.django_db
def test_portal_page_rejects_year_outside_supported_range(client):
    response = client.get("/player_tracking/portal/9999/")
    assert response.status_code == 404


@pytest.mark.django_db
def test_portal_page_renders(client, players, teams, annual_rosters, transactions):
    response = client.get(reverse("portal", args=[str(this_year)]))
    assert response.status_code == 200
    assert "Total Players in the Portal: 1"
    assert "Brooks Ey" in response.content.decode()
    assert "Devin" not in response.content.decode()


@pytest.mark.django_db
def test_portal_page_shows_date_entered(
    client, players, teams, annual_rosters, transactions
):
    response = client.get(reverse("portal", args=[str(this_year)]))
    assert response.status_code == 200
    assert f"Entered the portal</a> on June 15, {str(this_year)}" in str(
        response.content
    )


@pytest.mark.django_db
def test_portal_page_links_to_citation(
    client, players, teams, annual_rosters, transactions
):
    response = client.get(reverse("portal", args=[str(this_year)]))
    assert response.status_code == 200
    assert '<a href="https://x.com/brooks_ey/status/1794162572117303480">' in str(
        response.content
    )


@pytest.mark.django_db
def test_portal_page_shows_date_commited(
    client, players, teams, annual_rosters, transactions
):
    response = client.get(reverse("portal", args=[str(last_year)]))
    assert response.status_code == 200
    assert f"From the portal</a> on July 15, {str(last_year)}" in response.content.decode()


@pytest.mark.django_db
def test_portal_page_shows_outgoing_commit_school(
    client, players, teams, annual_rosters, transactions
):
    response = client.get(reverse("portal", args=[str(this_year)]))
    assert response.status_code == 200
    assert "Committed to Duke" in response.content.decode()


@pytest.mark.django_db
def test_portal_cards_show_incoming_headshot_and_outgoing_school_logo(
    client, players, teams, annual_rosters, transactions
):
    from player_tracking.models import Transaction

    Transaction.objects.create(
        player=players.devin_taylor,
        trans_event="Verbal Commitment from College",
        trans_date=date(this_year, 6, 14),
    )

    response = client.get(reverse("portal", args=[str(this_year)]))
    page = BeautifulSoup(response.content, "html.parser")
    cards = page.select("article.pt-record-card")
    incoming_card = next(card for card in cards if "Devin Taylor" in card.get_text())
    outgoing_card = next(card for card in cards if "Brooks Ey" in card.get_text())

    incoming_image = incoming_card.select_one("img.pt-portal-side-image")
    outgoing_image = outgoing_card.select_one("img.pt-portal-side-image")
    assert incoming_image["src"] == players.devin_taylor.headshot
    assert outgoing_image["src"] == teams.duke.logo
