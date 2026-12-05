from django import shortcuts
from django.http import HttpResponsePermanentRedirect

from index.views import save_traffic_data


def index(request):
    if "p" in request.GET:
        from news.views import wordpress_id_redirect

        return wordpress_id_redirect(request)
    legacy_page_redirects = {
        "19": ("B1G Standings", "/conference/index/"),
        "22": ("About IUBase", "/about/"),
    }
    page_redirect = legacy_page_redirects.get(request.GET.get("page_id"))
    if page_redirect:
        page_label, redirect_url = page_redirect
        save_traffic_data(request, page=page_label)
        return HttpResponsePermanentRedirect(redirect_url)

    from news.views import get_published_articles

    save_traffic_data(request, page="Main Index")
    return shortcuts.render(
        request,
        "index/home.html",
        {"latest_articles": get_published_articles()[:3]},
    )


def about(request):
    save_traffic_data(request, page="About IUBase")
    return shortcuts.render(request, "pages/about.html")


def legacy_standings(request):
    save_traffic_data(request, page="B1G Standings")
    return HttpResponsePermanentRedirect("/conference/index/")
