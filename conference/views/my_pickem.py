import datetime

from django import shortcuts, urls
from django.contrib.auth import decorators as auth
from django.db.models import Q
from django.utils import timezone

from conference import models as conf_models
from index.views import save_traffic_data


@auth.login_required
def view(request, spring_year):
    registration = conf_models.PickemRegisterAnnual.objects.filter(
        user=request.user,
        spring_year=spring_year,
    ).first()
    if registration is None:
        return shortcuts.redirect(urls.reverse("pickem_register", args=[spring_year]))

    today = timezone.localdate()
    if request.method == "POST":
        series = conf_models.ConfSeries.objects.filter(
            pk=request.POST.get("series"),
            start_date__gt=today,
            start_date__gte=datetime.date(int(spring_year), 1, 1),
            start_date__lt=datetime.date(int(spring_year) + 1, 1, 1),
        ).first()
        if series is not None:
            selected_team_id = request.POST.get("pick")
            if selected_team_id in {str(series.home_team_id), str(series.away_team_id)}:
                conf_models.Pick.objects.update_or_create(
                    user=request.user,
                    series=series,
                    defaults={"pick_id": selected_team_id, "result": "Incomplete"},
                )
        return shortcuts.redirect(urls.reverse("my_pickem", args=[spring_year]))

    series = conf_models.ConfSeries.objects.filter(
        start_date__gte=datetime.date(int(spring_year), 1, 1),
        start_date__lt=datetime.date(int(spring_year) + 1, 1, 1),
    ).filter(Q(start_date__month__lte=6)).order_by("start_date", "away_team__team_name")
    user_picks = {
        pick.series_id: pick
        for pick in conf_models.Pick.objects.filter(user=request.user, series__in=series)
    }
    weeks_by_start = {}
    for matchup in series:
        weeks_by_start.setdefault(matchup.start_date, []).append(
            {"series": matchup, "pick": user_picks.get(matchup.pk)}
        )
    weeks = [
        {"start_date": week_start, "series_rows": rows}
        for week_start, rows in sorted(weeks_by_start.items())
    ]

    content = {
        "page_title": f"My {spring_year} Pick'em",
        "spring_year": spring_year,
        "registration": registration,
        "conference_logo": conf_models.Conference.objects.filter(
            abbrev="B1G"
        ).values_list("logo_url", flat=True).first(),
        "weeks": weeks,
        "today": today,
    }
    save_traffic_data(request, page=content["page_title"])
    template_path = "conference/my_pickem.html"
    return shortcuts.render(request, template_path, content)
