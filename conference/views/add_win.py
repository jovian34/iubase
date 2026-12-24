import datetime

from django import shortcuts, urls
from django.db.models import Case, CharField, Value, When

from conference import models as conf_model

template_path = "conference/conf_schedule.html#series"


def away(request, conf_series):
    series = conf_model.ConfSeries.objects.get(pk=conf_series)
    if request.user.has_perm("conference.change_confseries") and request.META.get(
        "HTTP_HX_REQUEST"
    ):
        series.away_wins = series.away_wins + 1
        series.save()
        update_pick_results(series)
    else:
        return redirect_to_week(series)
    context = {
        "matchup": series,
        "today": datetime.date.today(),
    }
    return shortcuts.render(request, template_path, context)


def home(request, conf_series):
    series = conf_model.ConfSeries.objects.get(pk=conf_series)
    if request.user.has_perm("conference.change_confseries") and request.META.get(
        "HTTP_HX_REQUEST"
    ):
        series.home_wins = series.home_wins + 1
        series.save()
        update_pick_results(series)
    else:
        return redirect_to_week(series)
    context = {
        "matchup": series,
        "today": datetime.date.today(),
    }
    return shortcuts.render(request, template_path, context)


def tie(request, conf_series):
    series = conf_model.ConfSeries.objects.get(pk=conf_series)
    if request.user.has_perm("conference.change_confseries") and request.META.get(
        "HTTP_HX_REQUEST"
    ):
        series.home_wins = float(series.home_wins) + 0.5
        series.away_wins = float(series.away_wins) + 0.5
        series.save()
        update_pick_results(series)
    else:
        return redirect_to_week(series)
    context = {
        "matchup": series,
        "today": datetime.date.today(),
    }
    return shortcuts.render(request, template_path, context)


def update_pick_results(series):
    if series.home_wins + series.away_wins < 3:
        conf_model.Pick.objects.filter(series=series).update(result="Incomplete")
        return
    if series.home_wins == series.away_wins:
        conf_model.Pick.objects.filter(series=series, pick__isnull=False).update(
            result="Tie"
        )
        return

    winning_team_id = (
        series.home_team_id
        if series.home_wins > series.away_wins
        else series.away_team_id
    )
    conf_model.Pick.objects.filter(series=series, pick__isnull=False).update(
        result=Case(
            When(pick_id=winning_team_id, then=Value("Correct")),
            default=Value("Wrong"),
            output_field=CharField(),
        )
    )


def redirect_to_week(series):
    return shortcuts.redirect(
        urls.reverse(
            "conf_schedule_week",
            kwargs={
                "spring_year": series.start_date.year,
                "month": series.start_date.month,
                "day": series.start_date.day,
            },
        )
    )
