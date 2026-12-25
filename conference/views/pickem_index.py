import datetime

from django import shortcuts
from django.utils import timezone

from conference import models as conf_models
from conference.logic import year
from index.views import save_traffic_data


def view(request, spring_year=None):
    if spring_year is None:
        spring_year = year.get_spring_year()
    template_path = "conference/pickem_index.html"
    today = timezone.localdate()
    season_series = list(
        conf_models.ConfSeries.objects.filter(
            start_date__gte=datetime.date(int(spring_year), 1, 1),
            start_date__lt=datetime.date(int(spring_year) + 1, 1, 1),
        ).select_related("home_team", "away_team")
    )
    series_by_week = {}
    for series in season_series:
        series_by_week.setdefault(series.start_date, []).append(series)
    revealed_series_ids = [
        series.pk
        for week_series in series_by_week.values()
        if max(series.start_date for series in week_series) <= today
        for series in week_series
    ]
    locked_picks = conf_models.Pick.objects.filter(
        series_id__in=revealed_series_ids,
    ).select_related("user", "pick", "series", "series__home_team", "series__away_team")
    registrations = {
        registration.user_id: registration
        for registration in conf_models.PickemRegisterAnnual.objects.filter(
            spring_year=spring_year,
            user_id__in=[pick.user_id for pick in locked_picks],
        )
    }
    revealed_picks = [
        {"pick": pick, "display_name": registrations[pick.user_id].display_name}
        for pick in locked_picks
        if pick.user_id in registrations
    ]
    revealed_by_week = {}
    for entry in revealed_picks:
        series_date = entry["pick"].series.start_date
        revealed_by_week.setdefault(series_date, []).append(entry)
    revealed_weeks = [
        {"start_date": week_start, "entries": entries}
        for week_start, entries in sorted(revealed_by_week.items())
    ]
    results_by_user = {}
    for pick in locked_picks:
        if pick.user_id not in registrations:
            continue
        wins, losses = results_by_user.get(pick.user_id, (0, 0))
        if pick.result == "Correct":
            wins += 1
        elif pick.result == "Wrong":
            losses += 1
        results_by_user[pick.user_id] = (wins, losses)

    leaderboard_registrations = list(
        conf_models.PickemRegisterAnnual.objects.filter(
            spring_year=spring_year
        ).order_by("display_name")
    )
    leaderboard_rows = [
        {
            "display_name": registration.display_name,
            "user_id": registration.user_id,
            "is_podcast_host": registration.is_staff,
            "thumbnail_url": registration.thumbnail.url if registration.thumbnail else "",
            "favorite_team_logo": (
                registration.favorite_team.logo if registration.favorite_team else ""
            ),
            "favorite_team_name": str(registration.favorite_team)
            if registration.favorite_team
            else "",
            "wins": results_by_user.get(registration.user_id, (0, 0))[0],
            "losses": results_by_user.get(registration.user_id, (0, 0))[1],
        }
        for registration in leaderboard_registrations
    ]
    leaderboard_rows.sort(
        key=lambda row: (-row["wins"], row["losses"], row["display_name"].casefold())
    )
    podcast_leaderboard = [
        row for row in leaderboard_rows if row["is_podcast_host"]
    ]
    for board in (leaderboard_rows, podcast_leaderboard):
        previous_record = None
        for position, row in enumerate(board, start=1):
            record = (row["wins"], row["losses"])
            if record != previous_record:
                rank = position
                previous_record = record
            row["rank"] = rank
    context = {
        "page_title": f"{spring_year} B1G Series Pick'em Home",
        "spring_year": spring_year,
        "conference_logo": conf_models.Conference.objects.filter(
            abbrev="B1G"
        ).values_list("logo_url", flat=True).first(),
        "revealed_weeks": revealed_weeks,
        "podcast_leaderboard": podcast_leaderboard,
        "public_leaderboard": leaderboard_rows,
    }
    save_traffic_data(request, page=context["page_title"])
    return shortcuts.render(request, template_path, context)
