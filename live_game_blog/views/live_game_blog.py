from datetime import datetime

from django import http, shortcuts
from django.conf import settings
from django.urls import reverse

from conference import models as conf_models
from index import models as index_models
from index.views import AgentInfo, get_first_of_current_month, save_traffic_data, timezone
from live_game_blog import models as lgb_models
from live_game_blog.logic import wind


def view(request, game_pk):
    game = get_game_or_raise_404(game_pk)
    game_over = is_game_over(game_pk)
    spring_year = set_spring_year(game)
    set_roster_url_to_game_year(game, spring_year)
    away_conference, home_conference = get_conf_model(game)
    context = {
        "game": game,
        "entries": get_blog_entries(game_pk, game_over),
        "last_score": lgb_models.Scoreboard.objects.filter(game=game_pk).order_by(
            "-update_time"
        )[0],
        "game_over": game_over,
        "wind_dir": get_wind_dir(game),
        "away_conference": away_conference,
        "home_conference": home_conference,
    }
    matchup_verb = "vs." if game.neutral_site else "at"
    matchup = f"{game.away_team} {matchup_verb} {game.home_team}"
    context.update(
        {
            "canonical_url": (
                f"{settings.WAGTAILADMIN_BASE_URL.rstrip('/')}/"
                f"{reverse('live_game_blog', args=[game.pk]).lstrip('/')}"
            ),
            "meta_title": f"{matchup} | IUBase Live Game Blog",
            "meta_description": f"Live coverage of {matchup} from IUBase.",
        }
    )
    context["can_view_traffic"] = request.user.has_perm(
        "live_game_blog.change_game"
    )
    if context["can_view_traffic"]:
        current_time = datetime.now(timezone)
        page = str(game)
        traffic = index_models.TrafficCounter.objects.filter(
            page=page,
            timestamp__gte=get_first_of_current_month(),
        ).only("timestamp", "user_agent")
        agent_info = AgentInfo()
        month_hits = 0
        day_hits = 0
        for hit in traffic:
            if agent_info.categorize_user_agent(hit) == "bot":
                continue
            month_hits += 1
            if hit.timestamp.astimezone(timezone).date() == current_time.date():
                day_hits += 1
        context["month_hits"] = month_hits
        context["day_hits"] = day_hits

    template_path = "live_game_blog/live_game_blog.html"
    save_traffic_data(request=request, page=context["game"].__str__())
    return shortcuts.render(request, template_path, context)


def set_spring_year(game):
    spring_year = game.first_pitch.year
    if game.first_pitch.month > 7:
        spring_year += 1
    return spring_year


def set_roster_url_to_game_year(game, spring_year):
    if game.away_team.roster[-1] != "/":
        game.away_team.roster += "/"
    if game.home_team.roster[-1] != "/":
        game.home_team.roster += "/"

    if game.away_team.roster[-7:] == "season/":
        game.away_team.roster += f"{spring_year - 1}-{spring_year - 2000}"
    else:
        game.away_team.roster += f"{spring_year}/"

    if game.home_team.roster[-7:] == "season/":
        game.home_team.roster += f"{spring_year - 1}-{spring_year - 2000}"
    else:
        game.home_team.roster += f"{spring_year}/"


def get_blog_entries(game_pk, game_over):
    if game_over:
        blog_entries = lgb_models.BlogEntry.objects.filter(game=game_pk).order_by(
            "blog_time"
        )
    else:
        blog_entries = lgb_models.BlogEntry.objects.filter(game=game_pk).order_by(
            "-blog_time"
        )
    return blog_entries


def get_game_or_raise_404(game_pk):
    try:
        game = lgb_models.Game.objects.get(pk=game_pk)
    except lgb_models.Game.DoesNotExist:
        raise http.Http404
    return game


def is_game_over(game_pk):
    latest_scoreboard = lgb_models.Scoreboard.objects.filter(game=game_pk).order_by(
        "-update_time"
    )[0]
    return latest_scoreboard.game_status in ["final", "cancelled", "post-game"]


def get_wind_dir(game):
    if game.stadium_config and game.first_pitch_temp:
        return wind.get_wind_description(
            cf=game.stadium_config.orientation, blowing=game.first_pitch_wind_angle
        )
    else:
        return None


def get_conf_model(game):
    try:
        away_conference = conf_models.ConfTeam.objects.filter(
            team=game.away_team,
            fall_year_joined__lt=game.first_pitch.year,
        ).order_by("-fall_year_joined")[0]
        home_conference = conf_models.ConfTeam.objects.filter(
            team=game.home_team,
            fall_year_joined__lt=game.first_pitch.year,
        ).order_by("-fall_year_joined")[0]
        return away_conference, home_conference
    except IndexError:
        return None, None
