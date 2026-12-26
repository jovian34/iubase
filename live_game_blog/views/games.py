from django import shortcuts, urls
from django.db import models as db_models

from index.views import save_traffic_data
from live_game_blog import models as lgb_models


def upcoming(request):
    context = get_upcoming_games()
    if request.GET.get("view") == "completed":
        scoreboards = get_completed_scoreboards()
        year = request.GET.get("year", "")
        month = request.GET.get("month", "")
        all_years = sorted(
            {item.game.first_pitch.year for item in scoreboards if item.game.first_pitch},
            reverse=True,
        )
        if year.isdigit():
            scoreboards = [item for item in scoreboards if item.game.first_pitch and item.game.first_pitch.year == int(year)]
        else:
            year = ""
        if month.isdigit() and 1 <= int(month) <= 12:
            scoreboards = [item for item in scoreboards if item.game.first_pitch and item.game.first_pitch.month == int(month)]
        else:
            month = ""
        context.update({
            "view_mode": "completed",
            "completed_games": scoreboards,
            "years": all_years,
            "selected_year": year,
            "selected_month": month,
            "months": [(month_num, month_name) for month_num, month_name in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"), 1)],
        })
    else:
        context["view_mode"] = "upcoming"
    template_path = "live_game_blog/games.html"
    save_traffic_data(request=request, page=context["page_title"])
    return shortcuts.render(request, template_path, context)


def get_upcoming_games():
    finals = lgb_models.Scoreboard.objects.filter(
        db_models.Q(game_status="final")
        | db_models.Q(game_status="cancelled")
        | db_models.Q(game_status="post-game")
    )
    final_pks = [final.game.pk for final in finals]
    context = {
        "page_title": "iubase.com Live Game Blog Games",
        "games": lgb_models.Game.objects.exclude(pk__in=final_pks).order_by(
            "first_pitch"
        )[:6],
        "completed_preview": get_completed_scoreboards()[:3],
    }
    return context


def get_completed_scoreboards():
    scoreboards = lgb_models.Scoreboard.objects.select_related(
        "game", "game__away_team", "game__home_team"
    ).filter(
        db_models.Q(game_status="final")
        | db_models.Q(game_status="cancelled")
        | db_models.Q(game_status="post-game")
    ).order_by("-update_time")
    seen_games = set()
    completed = []
    for scoreboard in scoreboards:
        if scoreboard.game_id not in seen_games:
            seen_games.add(scoreboard.game_id)
            completed.append(scoreboard)
    return completed


def past(request):
    if request.META.get("HTTP_HX_REQUEST"):
        scoreboards = lgb_models.Scoreboard.objects.select_related("game").filter(
            game_status="final"
        ).order_by("-update_time")
        year = request.GET.get("year", "")
        month = request.GET.get("month", "")
        if year.isdigit():
            scoreboards = scoreboards.filter(game__first_pitch__year=int(year))
        else:
            year = ""
        if month.isdigit() and 1 <= int(month) <= 12:
            scoreboards = scoreboards.filter(game__first_pitch__month=int(month))
        else:
            month = ""
        context = {
            "scoreboards": scoreboards,
            "years": sorted({item.game.first_pitch.year for item in scoreboards}, reverse=True),
            "selected_year": year,
            "selected_month": month,
            "months": [(month_num, month_name) for month_num, month_name in enumerate(("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"), 1)],
        }
        template_path = "live_game_blog/partials/past_games.html"
        return shortcuts.render(request, template_path, context)
    else:
        return shortcuts.redirect(urls.reverse("games"))
