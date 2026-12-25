import datetime

from django import shortcuts
from django.utils import timezone

from conference import models as conf_models
from index.views import save_traffic_data


def view(request, spring_year, user_id):
    registration = shortcuts.get_object_or_404(
        conf_models.PickemRegisterAnnual,
        user_id=user_id,
        spring_year=spring_year,
    )
    today = timezone.localdate()
    picks = conf_models.Pick.objects.filter(
        user_id=user_id,
        series__start_date__gte=datetime.date(int(spring_year), 1, 1),
        series__start_date__lt=datetime.date(int(spring_year) + 1, 1, 1),
        series__start_date__lte=today,
    ).select_related(
        "pick",
        "series",
        "series__home_team",
        "series__away_team",
    ).order_by("series__start_date", "series__away_team__team_name")

    picks_by_week = {}
    for pick in picks:
        picks_by_week.setdefault(pick.series.start_date, []).append(pick)
    weeks = [
        {"start_date": start_date, "picks": week_picks}
        for start_date, week_picks in sorted(picks_by_week.items())
    ]
    context = {
        "page_title": f"{registration.display_name}'s {spring_year} Pick'em",
        "spring_year": spring_year,
        "registration": registration,
        "weeks": weeks,
    }
    save_traffic_data(request, page=context["page_title"])
    return shortcuts.render(request, "conference/pickem_user.html", context)
