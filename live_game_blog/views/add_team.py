from django import http, shortcuts, urls
from django.contrib.auth import decorators as auth

from conference import models as conf_models
from live_game_blog import forms as lgb_forms
from live_game_blog import models as lgb_models


@auth.login_required
def view(request):
    if not request.user.has_perm("live_game_blog.add_team"):
        return http.HttpResponseForbidden()
    elif request.method == "POST":
        return validate_posted_add_team_form_save_then_redirect(request)
    else:
        return initialize_blank_add_team_form_and_render_template(request)


def validate_posted_add_team_form_save_then_redirect(request):
    form = lgb_forms.AddTeamForm(request.POST)
    if form.is_valid():
        new_team = save_team(form)
        add_team_conf = conf_models.ConfTeam(
            team=new_team,
            conference=form.cleaned_data["conference"],
            fall_year_joined=form.cleaned_data["joined"],
        )
        add_team_conf.save()
        return shortcuts.redirect(
            urls.reverse("add_home_stadium_data", args=[new_team.pk])
        )
    else:
        return shortcuts.redirect(urls.reverse("games"))


def save_team(form):
    add_team = lgb_models.Team(
        team_name=form.cleaned_data["team_name"],
        abbreviation=form.cleaned_data["abbreviation"],
        mascot=form.cleaned_data["mascot"],
        logo=form.cleaned_data["logo"],
        stats=form.cleaned_data["stats"],
        roster=form.cleaned_data["roster"],
    )
    add_team.save()
    return lgb_models.Team.objects.get(
        team_name=form.cleaned_data["team_name"],
    )


def initialize_blank_add_team_form_and_render_template(request):
    context = {
        "form": lgb_forms.AddTeamForm(),
        "page_title": "Add Team",
    }
    template_path = "live_game_blog/add_team.html"
    return shortcuts.render(request, template_path, context)


@auth.login_required
def edit_abbreviations(request):
    if not request.user.has_perm("live_game_blog.change_team"):
        return http.HttpResponseForbidden()

    formset = lgb_forms.TeamAbbreviationFormSet(
        request.POST or None,
        queryset=lgb_models.Team.objects.all().order_by("team_name"),
        prefix="teams",
    )
    if request.method == "POST" and formset.is_valid():
        formset.save()
        return shortcuts.redirect(urls.reverse("edit_team_abbreviations"))

    return shortcuts.render(
        request,
        "live_game_blog/edit_team_abbreviations.html",
        {"formset": formset, "page_title": "Edit Team Abbreviations"},
    )
