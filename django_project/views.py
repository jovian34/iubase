from datetime import date
from urllib.parse import quote

from django import shortcuts
from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponsePermanentRedirect
from django.utils import timezone

from index.views import save_traffic_data
from conference import models as conference_models
from conference.logic import year as conference_year
from conference.views.standings import get_standings_for_year
from django.db.models import Q
from live_game_blog import models as lgb_models
from player_tracking import models as pt_models


def get_home_featured_game():
    scoreboards = (
        lgb_models.Scoreboard.objects.select_related(
            "game", "game__away_team", "game__home_team", "game__stadium_config"
        )
        .order_by("-update_time")
    )
    latest_scoreboards_by_game = {}
    for scoreboard in scoreboards:
        latest_scoreboards_by_game.setdefault(scoreboard.game_id, scoreboard)

    latest_scoreboards = list(latest_scoreboards_by_game.values())
    active_scoreboard = next(
        (
            scoreboard
            for scoreboard in latest_scoreboards
            if scoreboard.game_status == "in-progress"
        ),
        None,
    )
    if active_scoreboard:
        return {
            "game": active_scoreboard.game,
            "label": "In Progress",
        }

    completed_statuses = ("final", "cancelled", "post-game")
    completed_scoreboards = [
        scoreboard
        for scoreboard in latest_scoreboards
        if scoreboard.game_status in completed_statuses
    ]
    completed_game_ids = [scoreboard.game_id for scoreboard in completed_scoreboards]
    next_game = (
        lgb_models.Game.objects.select_related(
            "away_team", "home_team", "stadium_config"
        )
        .filter(first_pitch__gte=timezone.now())
        .exclude(pk__in=completed_game_ids)
        .order_by("first_pitch")
        .first()
    )
    if next_game:
        return {"game": next_game, "label": "Next Game"}

    last_scoreboard = max(
        completed_scoreboards,
        key=lambda scoreboard: (
            scoreboard.game.first_pitch is not None,
            scoreboard.game.first_pitch,
        ),
        default=None,
    )
    if last_scoreboard:
        return {"game": last_scoreboard.game, "label": "Last Game"}
    return None


def django_admin_google_login(request):
    return redirect_to_login(
        request.GET.get("next", "/"),
        login_url=settings.LOGIN_URL,
    )


def index(request):
    if "p" in request.GET:
        from news.views import wordpress_id_redirect

        return wordpress_id_redirect(request)
    legacy_page_redirects = {
        "19": ("B1G Standings", "/conference/index/"),
        "20": ("Talking Hoosier Baseball", "/news/podcasts/"),
        "21": ("Hot Corner", "/player_tracking/"),
        "22": ("About IUBase", "/about/"),
        "23": ("Contact", "/about/"),
        "302": ("Future Hoosiers", "/player_tracking/"),
        "604": ("Hoosier Baseball Alumni", "/player_tracking/players/"),
    }
    page_redirect = legacy_page_redirects.get(request.GET.get("page_id"))
    if page_redirect:
        page_label, redirect_url = page_redirect
        save_traffic_data(request, page=page_label)
        return HttpResponsePermanentRedirect(redirect_url)

    from news.views import get_published_articles

    save_traffic_data(request, page="Main Index")
    standings_year = (
        conference_models.ConfSeries.objects.filter(
            Q(home_wins__gt=0) | Q(away_wins__gt=0)
        )
        .order_by("-start_date")
        .values_list("start_date__year", flat=True)
        .first()
    )
    conference_logo = conference_models.Conference.objects.filter(
        abbrev="B1G"
    ).values_list("logo_url", flat=True).first()
    today = date.today()
    next_spring_roster_year = today.year + (1 if today.month in [11, 12] else 0)
    spring_roster_action_photo = (
        pt_models.AnnualRoster.objects.filter(
            spring_year=next_spring_roster_year,
            team__team_name="Indiana",
            status="Spring Roster",
            player__action_shot__gt="",
        )
        .order_by("?")
        .values_list("player__action_shot", flat=True)
        .first()
    )
    return shortcuts.render(
        request,
        "index/home.html",
        {
            "latest_articles": [
                article
                for article in get_published_articles()
                if not article.is_podcast_episode
            ][:1],
            "latest_podcast_articles": [
                article
                for article in get_published_articles()
                if article.is_podcast_episode
            ][:1],
            "home_featured_game": get_home_featured_game(),
            "next_spring_roster_year": next_spring_roster_year,
            "spring_roster_action_photo": spring_roster_action_photo,
            "upcoming_conference_schedule_year": conference_year.get_spring_year(),
            "standings_year": standings_year,
            "conference_logo": conference_logo,
            "home_standings": (
                get_standings_for_year(standings_year)
                if standings_year is not None
                else []
            ),
        },
    )


def about(request):
    save_traffic_data(request, page="About IUBase")
    return shortcuts.render(request, "pages/about.html")


def legacy_standings(request):
    return legacy_url_redirect(
        request,
        destination="/conference/index/",
        page_label="B1G Standings",
    )


def legacy_url_redirect(request, destination, page_label):
    save_traffic_data(request, page=page_label)
    return HttpResponsePermanentRedirect(destination)


def legacy_wordpress_media_redirect(request, media_path):
    location = (
        f"https://{settings.SPACES_CDN_DOMAIN}/wp-content/uploads/"
        f"{quote(media_path, safe='/')}"
    )
    query_string = request.META.get("QUERY_STRING")
    if query_string:
        location = f"{location}?{query_string}"
    return HttpResponsePermanentRedirect(location)
