import datetime
import random

from django import shortcuts, urls
from django.contrib.auth import decorators as auth
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.utils import timezone

from conference import models as conf_models
from index.views import save_traffic_data
from live_game_blog import models as lgb_models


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
        Q(start_date__gt=today)
        | Q(start_date__gte=today - datetime.timedelta(days=2), start_date__lte=today),
        start_date__gte=datetime.date(int(spring_year), 1, 1),
        start_date__lt=datetime.date(int(spring_year) + 1, 1, 1),
    ).filter(Q(start_date__month__lte=6)).select_related(
        "home_team", "away_team"
    ).order_by("start_date", "away_team__team_name")
    user_picks = {
        pick.series_id: pick
        for pick in conf_models.Pick.objects.filter(user=request.user, series__in=series)
    }
    weeks_by_start = {}
    for matchup in series:
        weeks_by_start.setdefault(matchup.start_date, []).append(
            {"series": matchup, "pick": user_picks.get(matchup.pk)}
        )
    weeks = []
    for week_start, rows in sorted(weeks_by_start.items()):
        home_teams = list({row["series"].home_team for row in rows})
        team_ballparks = []
        for home_team in home_teams:
            home_stadium = (
                lgb_models.HomeStadium.objects.filter(
                    team=home_team,
                    designate_date__lte=week_start,
                    stadium_config__photo__isnull=False,
                )
                .exclude(stadium_config__photo="")
                .select_related("stadium_config")
                .order_by("-designate_date")
                .first()
            )
            if home_stadium is not None:
                team_ballparks.append((home_team, home_stadium.stadium_config.photo))
        if team_ballparks:
            home_team, stadium_image = random.choice(team_ballparks)
        else:
            home_team = random.choice(home_teams)
            stadium_image = None
        weeks.append(
            {
                "start_date": week_start,
                "home_team": home_team,
                "stadium_image": stadium_image,
                "series_rows": rows,
            }
        )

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


@auth.login_required
def week(request, spring_year, start_date):
    try:
        start_date = datetime.date.fromisoformat(start_date)
    except (TypeError, ValueError):
        raise Http404("Pick'em week is not available")

    registration = conf_models.PickemRegisterAnnual.objects.filter(
        user=request.user,
        spring_year=spring_year,
    ).first()
    if registration is None:
        return shortcuts.redirect(urls.reverse("pickem_register", args=[spring_year]))

    today = timezone.localdate()
    if start_date < today - datetime.timedelta(days=2):
        raise Http404("Pick'em week is not available")
    series = list(
        conf_models.ConfSeries.objects.filter(
            start_date=start_date,
            start_date__gte=datetime.date(int(spring_year), 1, 1),
            start_date__lt=datetime.date(int(spring_year) + 1, 1, 1),
            start_date__month__lte=6,
        )
        .select_related("home_team", "away_team")
        .order_by("away_team__team_name")
    )
    if not series:
        raise Http404("Pick'em week is not available")

    saved = False
    form_error = False
    if request.method == "POST" and start_date > today:
        selected_team_ids = {
            matchup.pk: request.POST.get(f"pick_{matchup.pk}") for matchup in series
        }
        all_selections_valid = all(
            selected_team_ids[matchup.pk]
            in {str(matchup.home_team_id), str(matchup.away_team_id)}
            for matchup in series
        )
        if all_selections_valid:
            with transaction.atomic():
                for matchup in series:
                    conf_models.Pick.objects.update_or_create(
                        user=request.user,
                        series=matchup,
                        defaults={
                            "pick_id": selected_team_ids[matchup.pk],
                            "result": "Incomplete",
                        },
                    )
            saved = True
        else:
            form_error = True
        if not request.headers.get("HX-Request"):
            if saved:
                return shortcuts.redirect(urls.reverse("my_pickem", args=[spring_year]))

    user_picks = {
        pick.series_id: pick
        for pick in conf_models.Pick.objects.filter(
            user=request.user,
            series__in=series,
        )
    }
    rows = [
        {
            "series": matchup,
            "pick": user_picks.get(matchup.pk),
            "is_results": matchup.start_date <= today,
            "pick_status": _pick_status(matchup, user_picks.get(matchup.pk)),
        }
        for matchup in series
    ]
    details_id = f"pickem-week-details-{start_date.isoformat()}"
    context = {
        "spring_year": spring_year,
        "start_date": start_date,
        "series_rows": rows,
        "week_url": urls.reverse(
            "my_pickem_week", args=[spring_year, start_date.isoformat()]
        ),
        "details_id": details_id,
        "today": today,
        "saved": saved,
        "form_error": form_error,
    }
    return shortcuts.render(
        request,
        "conference/partials/pickem_week_form.html",
        context,
    )


def _pick_status(series, pick):
    if pick is None:
        return ""
    if pick.result == "Correct":
        return "correct"
    if pick.result == "Wrong":
        return "wrong"
    if pick.result == "Tie":
        return "tie"
    picked_wins = (
        series.home_wins if pick.pick_id == series.home_team_id else series.away_wins
    )
    opponent_wins = (
        series.away_wins if pick.pick_id == series.home_team_id else series.home_wins
    )
    if picked_wins > opponent_wins:
        return "leading"
    if picked_wins < opponent_wins:
        return "behind"
    return "tied"
