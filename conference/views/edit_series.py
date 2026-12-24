import datetime

from django import http, shortcuts, urls

from conference import forms as conf_forms
from conference import models as conf_models
from conference.views.add_win import update_pick_results


def view(request, conf_series):
    series = conf_models.ConfSeries.objects.get(pk=conf_series)
    if not request.user.has_perm("conference.change_confseries"):
        return http.HttpResponseForbidden()
    if request.META.get("HTTP_HX_REQUEST") != "true":
        return shortcuts.redirect(
            urls.reverse(
                "conf_schedule_week",
                args=[series.start_date.year, series.start_date.month, series.start_date.day],
            )
        )

    form = conf_forms.EditConferenceSeriesForm(
        request.POST or None,
        instance=series,
        spring_year=series.start_date.year,
    )
    if request.method == "POST" and form.is_valid():
        previous_start_date = series.start_date
        series = form.save()
        update_pick_results(series)
        if series.start_date != previous_start_date:
            response = http.HttpResponse(status=204)
            response["HX-Redirect"] = urls.reverse(
                "conf_schedule", args=[series.start_date.year]
            )
            return response
        return shortcuts.render(
            request,
            "conference/conf_schedule.html#series",
            {"matchup": series, "today": datetime.date.today()},
        )

    if request.method == "POST":
        return shortcuts.render(
            request,
            "conference/conf_schedule.html#series",
            {
                "matchup": series,
                "edit_form": form,
                "today": datetime.date.today(),
            },
        )

    return shortcuts.render(
        request,
        "conference/edit_series_form.html",
        {"form": form, "series": series},
    )
