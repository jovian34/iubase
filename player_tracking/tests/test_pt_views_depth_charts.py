import pytest
from bs4 import BeautifulSoup
from django.urls import reverse
from datetime import date

from accounts.tests.fixtures import staff_josh
from live_game_blog.tests.fixtures.teams import teams
from player_tracking.tests.fixtures.players import players
from player_tracking.tests.fixtures.annual_rosters import annual_rosters


this_year = date.today().year


@pytest.mark.django_db
def test_spring_depth_chart_renders_indiana_players(
    client, players, teams, annual_rosters
):
    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))
    assert response.status_code == 200
    assert "Catcher" in str(response.context)
    assert f"Spring {this_year - 1} Available Depth Chart" in response.content.decode()
    assert "Devin Taylor" in response.content.decode()
    assert "Nick" not in response.content.decode()  # on different team


@pytest.mark.django_db
def test_spring_depth_chart_shows_percentage_from_outside_indiana(
    client, players, teams, annual_rosters
):
    players.ryan_kraft.home_state = "IN"
    players.ryan_kraft.save()
    players.devin_taylor.home_state = "OH"
    players.devin_taylor.save()

    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))

    assert "50% are from outside of Indiana" in response.content.decode()


@pytest.mark.django_db
def test_spring_depth_chart_shows_no_roster_without_rosters(
    client,
    players,
    teams,
):
    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))
    assert response.status_code == 200
    assert f"Spring {this_year - 1} Roster not yet announced" in response.content.decode()
    assert "Devin Taylor" not in response.content.decode()


@pytest.mark.django_db
def test_spring_depth_chart_displays_expected_starter_for_specific_role(
    client, annual_rosters, players, teams
):
    annual_rosters.rk_soph.expected_starting_position = "SP Friday"
    annual_rosters.rk_soph.save(update_fields=["expected_starting_position"])

    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))
    content = response.content.decode()

    assert response.status_code == 200
    assert "Expected Starters" in content
    assert "SP Friday" in content
    assert "Ryan Kraft" in content


@pytest.mark.django_db
def test_admin_can_select_expected_starter_from_current_spring_roster(
    client, staff_josh, annual_rosters
):
    url = reverse("spring_depth_chart", args=[f"{this_year - 1}"])
    response = client.get(url)

    assert response.status_code == 200
    assert 'name="expected_starter_SP Friday"' in response.content.decode()

    response = client.post(
        url,
        {"expected_starter_SP Friday": annual_rosters.rk_soph.pk},
    )

    assert response.status_code == 302
    annual_rosters.rk_soph.refresh_from_db()
    assert annual_rosters.rk_soph.expected_starting_position == "SP Friday"


@pytest.mark.django_db
def test_expected_pitcher_roles_only_offer_pitchers(
    client, staff_josh, annual_rosters
):
    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))
    page = BeautifulSoup(response.content, "html.parser")

    for role in ("SP Friday", "SP Saturday", "SP Sunday", "SP Midweek", "Closer"):
        options = page.select_one(f'select[name="expected_starter_{role}"]')
        assert options is not None
        option_text = options.get_text(" ", strip=True)
        assert "Ryan Kraft" in option_text
        assert "Devin Taylor" not in option_text

    first_base_options = page.select_one('select[name="expected_starter_1B"]')
    assert "Devin Taylor" in first_base_options.get_text(" ", strip=True)


@pytest.mark.django_db
def test_position_player_roles_only_offer_matching_primary_or_secondary_positions(
    client, staff_josh, annual_rosters
):
    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))
    page = BeautifulSoup(response.content, "html.parser")

    for role in ("1B", "LF", "RF"):
        options = page.select_one(f'select[name="expected_starter_{role}"]')
        assert "Devin Taylor" in options.get_text(" ", strip=True)

    for role in ("2B", "SS", "3B", "CF", "C"):
        options = page.select_one(f'select[name="expected_starter_{role}"]')
        assert "Devin Taylor" not in options.get_text(" ", strip=True)

    dh_options = page.select_one('select[name="expected_starter_DH"]')
    assert "Devin Taylor" in dh_options.get_text(" ", strip=True)
    assert "Ryan Kraft" not in dh_options.get_text(" ", strip=True)


@pytest.mark.django_db
def test_expected_pitchers_show_throwing_hand_before_their_names(
    client, players, annual_rosters
):
    annual_rosters.rk_soph.expected_starting_position = "SP Friday"
    annual_rosters.rk_soph.save(update_fields=["expected_starting_position"])
    annual_rosters.br_fresh.expected_starting_position = "Closer"
    annual_rosters.br_fresh.save(update_fields=["expected_starting_position"])

    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))
    content = BeautifulSoup(response.content, "html.parser").get_text(" ", strip=True)

    assert "LHP Ryan Kraft" in content
    assert "RHP Brayden Risedorph" in content


@pytest.mark.django_db
def test_changing_expected_starter_clears_previous_roster_assignment(
    client, staff_josh, annual_rosters
):
    old_starter = annual_rosters.rk_soph
    new_starter = annual_rosters.br_fresh
    old_starter.expected_starting_position = "SP Friday"
    old_starter.save(update_fields=["expected_starting_position"])

    response = client.post(
        reverse("spring_depth_chart", args=[f"{this_year - 1}"]),
        {"expected_starter_SP Friday": new_starter.pk},
    )

    assert response.status_code == 302
    old_starter.refresh_from_db()
    new_starter.refresh_from_db()
    assert old_starter.expected_starting_position is None
    assert new_starter.expected_starting_position == "SP Friday"


@pytest.mark.django_db
def test_expected_starter_card_shows_small_right_aligned_headshot(
    client, players, annual_rosters
):
    annual_rosters.dt_fresh.expected_starting_position = "1B"
    annual_rosters.dt_fresh.save(update_fields=["expected_starting_position"])

    response = client.get(reverse("spring_depth_chart", args=[f"{this_year - 1}"]))
    page = BeautifulSoup(response.content, "html.parser")
    headshot = page.select_one(".pt-expected-starter-headshot")

    assert headshot is not None
    assert headshot["src"] == players.devin_taylor.headshot
    assert "pt-expected-starter-headshot--right" in headshot["class"]
