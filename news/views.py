from django.http import HttpResponsePermanentRedirect
from django.shortcuts import get_object_or_404, render

from news.models import Article


def article_index(request):
    articles = Article.objects.filter(published_at__isnull=False).order_by(
        "-published_at", "title"
    )
    return render(request, "news/article_index.html", {"articles": articles})


def wordpress_id_redirect(request):
    wordpress_id = request.GET.get("p")
    if not wordpress_id.isdecimal():
        return render(request, "404.html", status=404)
    article = get_object_or_404(Article, wordpress_id=int(wordpress_id))
    return HttpResponsePermanentRedirect(f"/{article.slug}/")


def article_detail(request, slug):
    article = get_object_or_404(Article, slug=slug)
    return render(request, "news/article_detail.html", {"article": article})
