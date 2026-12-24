from urllib.parse import quote

from django import shortcuts
from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponsePermanentRedirect

from index.views import save_traffic_data
from conference import models as conference_models
from conference.views.standings import get_standings_for_year
from django.db.models import Q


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
    return shortcuts.render(
        request,
        "index/home.html",
        {
            "latest_articles": get_published_articles()[:3],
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
