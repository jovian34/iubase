from django import shortcuts, urls


def index(request):
    if "p" in request.GET:
        from news.views import wordpress_id_redirect

        return wordpress_id_redirect(request)
    return shortcuts.redirect(urls.reverse("index"))


def about(request):
    return shortcuts.render(request, "pages/about.html")
