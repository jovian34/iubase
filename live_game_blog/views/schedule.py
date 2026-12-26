import datetime

import pytz
from django import shortcuts
from django.db.models import Q

from live_game_blog import models as lgb_models

eastern = pytz.timezone("America/New_York")
spring_year = datetime.date.today().year
if datetime.date.today().month > 8:
    spring_year = datetime.date.today().year + 1


def view(request, spring_year=spring_year):
    template_path = "live_game_blog/schedule.html"
    iu = lgb_models.Team.objects.get(team_name="Indiana")
    context = {
        "games": lgb_models.Game.objects.filter(
            Q(
                first_pitch__gt=eastern.localize(
                    datetime.datetime(int(spring_year)-1, 9, 1)
                )
            )
            & Q(
                first_pitch__lt=eastern.localize(
                    datetime.datetime(int(spring_year), 8, 1)
                )
            )
            & (Q(home_team=iu) | Q(away_team=iu))
        ).order_by("first_pitch"),
        "page_title": f"{spring_year} Indiana University Baseball Schedule",
        "spring_year": int(spring_year),
    }
    games = list(context["games"])
    final_scoreboards = lgb_models.Scoreboard.objects.filter(
        game_id__in=[game.pk for game in games],
        game_status__in=("final", "cancelled", "post-game"),
    ).order_by("-update_time")
    scoreboard_by_game = {}
    for scoreboard in final_scoreboards:
        scoreboard_by_game.setdefault(scoreboard.game_id, scoreboard)
    for game in games:
        game.completed_scoreboard = scoreboard_by_game.get(game.pk)
    context["games"] = games
    return shortcuts.render(request, template_path, context)
