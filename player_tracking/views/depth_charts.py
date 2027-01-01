from django.db import transaction
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.db.models.functions import Lower
from django.shortcuts import redirect, render
from django.urls import reverse

from index.views import save_traffic_data
from player_tracking import choices
from player_tracking.models import AnnualRoster
from player_tracking.views.player_locations import (
    calculate_outside_indiana_percentage,
)


def spring_depth_chart(request, spring_year):
    can_edit_starters = request.user.is_authenticated and request.user.has_perm(
        "player_tracking.change_annualroster"
    )
    positions = [position[0] for position in choices.POSITIONS]
    players = list(
        AnnualRoster.objects.filter(spring_year=spring_year)
        .filter(team__team_name="Indiana")
        .filter(status="Spring Roster")
        .select_related("player")
        .order_by(Lower("player__last"))
    )
    pitchers = [roster for roster in players if roster.primary_position == "Pitcher"]
    if request.method == "POST":
        if not can_edit_starters:
            return HttpResponseForbidden()
        selected_rosters = {}
        for position, _label in choices.EXPECTED_STARTER_POSITIONS:
            roster_id = request.POST.get(f"expected_starter_{position}", "")
            if roster_id:
                eligible_players = eligible_expected_starters(
                    position,
                    players,
                    pitchers,
                )
                roster_by_id = {
                    str(roster.pk): roster for roster in eligible_players
                }
                roster = roster_by_id.get(roster_id)
                if roster is None:
                    return HttpResponseBadRequest("Select players from this spring roster.")
                selected_rosters[position] = roster

        with transaction.atomic():
            AnnualRoster.objects.filter(
                spring_year=spring_year,
                expected_starting_position__isnull=False,
            ).update(expected_starting_position=None)
            for position, roster in selected_rosters.items():
                AnnualRoster.objects.filter(pk=roster.pk).update(
                    expected_starting_position=position
                )
        return redirect(reverse("spring_depth_chart", args=[spring_year]))

    expected_starters_by_position = {
        roster.expected_starting_position: roster
        for roster in players
        if roster.expected_starting_position
    }
    expected_starters = [
        {
            "position": position,
            "roster": expected_starters_by_position.get(position),
            "throwing_hand": _throwing_hand(
                expected_starters_by_position.get(position)
            ),
            "players": eligible_expected_starters(position, players, pitchers),
        }
        for position, _label in choices.EXPECTED_STARTER_POSITIONS
    ]
    if players:
        page_title = f"Spring {spring_year} Available Depth Chart"
    else:
        page_title = f"Spring {spring_year} Roster not yet announced"
    context = {
        "players": players,
        "page_title": page_title,
        "positions": positions,
        "expected_starters": expected_starters,
        "can_edit_starters": can_edit_starters,
        "outside_indiana_percentage": calculate_outside_indiana_percentage(
            roster.player for roster in players
        ),
    }
    save_traffic_data(request=request, page=context["page_title"])
    return render(request, "player_tracking/depth_chart.html", context)


def eligible_expected_starters(position, players, pitchers):
    if position in choices.EXPECTED_STARTER_PITCHER_POSITIONS:
        return pitchers
    if position == "DH":
        return [roster for roster in players if roster.primary_position != "Pitcher"]
    roster_position = choices.EXPECTED_STARTER_ROSTER_POSITION_BY_ROLE.get(position)
    if roster_position is None:
        return players
    return [
        roster
        for roster in players
        if roster.primary_position == roster_position
        or roster.secondary_position == roster_position
    ]


def _throwing_hand(roster):
    if roster is None or roster.primary_position != "Pitcher":
        return None
    return {"Left": "LHP", "Right": "RHP"}.get(roster.player.throws)
