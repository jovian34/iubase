from django.http import Http404, HttpResponsePermanentRedirect
from django.shortcuts import get_object_or_404, render
from urllib.parse import unquote

from news.models import Article
from news.models_wagtail import ArticlePage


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
    page = ArticlePage.objects.live().filter(wordpress_id=article.wordpress_id).first()
    if page:
        return HttpResponsePermanentRedirect(f"/{page.slug}/")
    return HttpResponsePermanentRedirect(f"/{article.slug}/")


def get_article_by_legacy_slug(slug):
    article = Article.objects.filter(slug=slug).first()
    if article:
        return article
    return next(
        (
            candidate
            for candidate in Article.objects.filter(slug__contains="%")
            if unquote(candidate.slug) == slug
        ),
        None,
    )


def article_detail(request, slug):
    page = ArticlePage.objects.live().filter(slug=slug).first()
    if page:
        return page.serve(request)
    article = get_article_by_legacy_slug(slug)
    if article is None:
        raise Http404
    page = ArticlePage.objects.live().filter(wordpress_id=article.wordpress_id).first()
    if page and page.slug != slug:
        return HttpResponsePermanentRedirect(f"/{page.slug}/")
    if page:
        return page.serve(request)
    return render(request, "news/article_detail.html", {"article": article})
