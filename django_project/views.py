from django import shortcuts

from index.views import save_traffic_data


def index(request):
    if "p" in request.GET:
        from news.views import wordpress_id_redirect

        return wordpress_id_redirect(request)

    from news.views import get_published_articles

    save_traffic_data(request, page="Main Index")
    return shortcuts.render(
        request,
        "index/home.html",
        {"latest_articles": get_published_articles()[:3]},
    )


def about(request):
    return shortcuts.render(request, "pages/about.html")
