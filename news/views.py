from email.utils import format_datetime
from xml.etree import ElementTree

from django.conf import settings
from django.core.paginator import Paginator
from django.http import Http404, HttpResponsePermanentRedirect
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from urllib.parse import quote, unquote
from calendar import month_name

from news.models import Article
from news.models_wagtail import ArticlePage
from index.views import save_traffic_data


ITUNES_NAMESPACE = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ATOM_NAMESPACE = "http://www.w3.org/2005/Atom"
PODCAST_NAMESPACE = "https://podcastindex.org/namespace/1.0"
ElementTree.register_namespace("itunes", ITUNES_NAMESPACE)
ElementTree.register_namespace("atom", ATOM_NAMESPACE)
ElementTree.register_namespace("podcast", PODCAST_NAMESPACE)


def podcast_feed(request):
    site_url = settings.WAGTAILADMIN_BASE_URL.rstrip("/")
    feed_url = f"{site_url}/feed/podcast/"
    podcast_title = "Talking Hoosier Baseball from iubase.com"

    rss = ElementTree.Element("rss", {"version": "2.0"})
    channel = ElementTree.SubElement(rss, "channel")
    ElementTree.SubElement(channel, "title").text = podcast_title
    ElementTree.SubElement(channel, "link").text = f"{site_url}/"
    ElementTree.SubElement(channel, "description").text = (
        "Discussions about Indiana University's baseball team"
    )
    ElementTree.SubElement(channel, "language").text = "en-US"
    ElementTree.SubElement(
        channel,
        f"{{{ATOM_NAMESPACE}}}link",
        {"href": feed_url, "rel": "self", "type": "application/rss+xml"},
    )
    ElementTree.SubElement(channel, f"{{{ITUNES_NAMESPACE}}}author").text = podcast_title
    ElementTree.SubElement(channel, f"{{{ITUNES_NAMESPACE}}}explicit").text = "false"
    ElementTree.SubElement(channel, f"{{{ITUNES_NAMESPACE}}}type").text = "episodic"
    ElementTree.SubElement(
        channel,
        f"{{{ITUNES_NAMESPACE}}}image",
        {
            "href": (
                "https://adrastea.tor1.cdn.digitaloceanspaces.com/"
                "wp-content/uploads/2025/02/walk-off-square-zoom-1500.jpg"
            )
        },
    )
    owner = ElementTree.SubElement(channel, f"{{{ITUNES_NAMESPACE}}}owner")
    ElementTree.SubElement(owner, f"{{{ITUNES_NAMESPACE}}}name").text = podcast_title
    ElementTree.SubElement(owner, f"{{{ITUNES_NAMESPACE}}}email").text = (
        "gohoosiers@iubase.com"
    )
    category = ElementTree.SubElement(
        channel, f"{{{ITUNES_NAMESPACE}}}category", {"text": "Sports"}
    )
    ElementTree.SubElement(
        category, f"{{{ITUNES_NAMESPACE}}}category", {"text": "Baseball"}
    )
    ElementTree.SubElement(
        channel, f"{{{PODCAST_NAMESPACE}}}guid"
    ).text = "b161a3be-f1ef-5307-96ab-deb17d8d5a28"
    ElementTree.SubElement(
        channel, f"{{{PODCAST_NAMESPACE}}}medium"
    ).text = "podcast"

    wagtail_episodes = list(
        ArticlePage.objects.live()
        .filter(
            is_podcast_episode=True,
            published_at__isnull=False,
            podcast_audio_url__gt="",
        )
        .order_by("-published_at", "title")
    )
    synced_wordpress_ids = set(
        ArticlePage.objects.filter(wordpress_id__isnull=False).values_list(
            "wordpress_id", flat=True
        )
    )
    legacy_episodes = list(
        Article.objects.filter(
            is_podcast_episode=True,
            published_at__isnull=False,
            podcast_audio_url__gt="",
        )
        .exclude(wordpress_id__in=synced_wordpress_ids)
        .order_by("-published_at", "title")
    )
    episodes = wagtail_episodes + legacy_episodes
    episodes.sort(key=lambda episode: episode.title)
    episodes.sort(key=lambda episode: episode.published_at, reverse=True)
    for episode in episodes:
        item = ElementTree.SubElement(channel, "item")
        ElementTree.SubElement(item, "title").text = episode.title
        ElementTree.SubElement(item, "link").text = f"{site_url}/{episode.slug}/"
        ElementTree.SubElement(item, "pubDate").text = format_datetime(
            episode.published_at
        )
        guid = episode.podcast_guid or f"{site_url}/{episode.slug}/"
        ElementTree.SubElement(item, "guid", {"isPermaLink": "false"}).text = guid
        ElementTree.SubElement(item, "description").text = episode.body
        ElementTree.SubElement(
            item,
            "enclosure",
            {
                "url": episode.podcast_audio_url,
                "length": str(episode.podcast_audio_length or 0),
                "type": "audio/mpeg",
            },
        )
        ElementTree.SubElement(
            item, f"{{{ITUNES_NAMESPACE}}}episodeType"
        ).text = "full"
        if episode.podcast_duration:
            ElementTree.SubElement(
                item, f"{{{ITUNES_NAMESPACE}}}duration"
            ).text = episode.podcast_duration

    xml = ElementTree.tostring(rss, encoding="utf-8", xml_declaration=True)
    return HttpResponse(xml, content_type="application/rss+xml; charset=utf-8")


def get_published_articles(podcast_only=False):
    wagtail_queryset = ArticlePage.objects.live().filter(published_at__isnull=False)
    legacy_queryset = Article.objects.filter(published_at__isnull=False)
    if podcast_only:
        wagtail_queryset = wagtail_queryset.filter(is_podcast_episode=True)
        legacy_queryset = legacy_queryset.filter(is_podcast_episode=True)

    wagtail_articles = list(
        wagtail_queryset.order_by("-published_at", "title")
    )
    synced_wordpress_ids = set(
        ArticlePage.objects.filter(wordpress_id__isnull=False).values_list(
            "wordpress_id", flat=True
        )
    )
    legacy_articles = list(
        legacy_queryset
        .exclude(wordpress_id__in=synced_wordpress_ids)
        .order_by("-published_at", "title")
    )
    articles = wagtail_articles + legacy_articles
    articles.sort(key=lambda article: article.title)
    articles.sort(key=lambda article: article.published_at, reverse=True)
    return articles


def article_index(request):
    save_traffic_data(request, page="News Index")
    return render_article_index(request, podcast_only=False, news_only=True)


def render_article_index(request, podcast_only, news_only=False):
    articles = get_published_articles(podcast_only=podcast_only)
    if news_only:
        articles = [article for article in articles if not article.is_podcast_episode]
    years = sorted({article.published_at.year for article in articles}, reverse=True)
    year = request.GET.get("year", "")
    month = request.GET.get("month", "")
    if year.isdigit():
        articles = [article for article in articles if article.published_at.year == int(year)]
    else:
        year = ""
    if month.isdigit() and 1 <= int(month) <= 12:
        articles = [article for article in articles if article.published_at.month == int(month)]
    else:
        month = ""
    page_obj = Paginator(articles, 20).get_page(request.GET.get("page"))
    site_url = settings.WAGTAILADMIN_BASE_URL.rstrip("/")
    page_title = "Talking Hoosier Baseball" if podcast_only else "IUBase News"
    canonical_path = "/news/podcasts/" if podcast_only else "/news/"
    return render(
        request,
        "news/article_index.html",
        {
            "articles": page_obj.object_list,
            "page_obj": page_obj,
            "page_title": page_title,
            "canonical_url": f"{site_url}{canonical_path}",
            "years": years,
            "months": [(month, month_name[month]) for month in range(1, 13)],
            "selected_year": year,
            "selected_month": month,
            "filter_query": (f"year={year}" if year else "") + (f"&month={month}" if month else ""),
            "meta_description": (
                "Podcast episodes and postgame media from IUBase."
                if podcast_only
                else "Latest Indiana Hoosiers baseball news and coverage from IUBase."
            ),
            "social_image_url": (
                "https://adrastea.tor1.cdn.digitaloceanspaces.com/"
                "wp-content/uploads/2025/02/walk-off-square-zoom-1500.jpg"
                if podcast_only
                else None
            ),
        },
    )


def podcast_index(request):
    save_traffic_data(request, page="Podcast Index")
    response = render_article_index(request, podcast_only=True)
    return response


def sitemap(request):
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    site_url = settings.WAGTAILADMIN_BASE_URL.rstrip("/")
    paths = [
        "/",
        "/news/",
        "/news/podcasts/",
        "/about/",
        "/conference/index/",
        "/live_game_blog/",
        "/player_tracking/",
    ]
    paths.extend(
        f"/{quote(page.slug, safe='-')}/"
        for page in ArticlePage.objects.live()
        .filter(published_at__isnull=False)
        .order_by("slug")
    )

    root = ElementTree.Element(f"{{{namespace}}}urlset")
    for path in paths:
        url = ElementTree.SubElement(root, f"{{{namespace}}}url")
        ElementTree.SubElement(url, f"{{{namespace}}}loc").text = f"{site_url}{path}"

    xml = ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def wordpress_id_redirect(request):
    wordpress_id = request.GET.get("p")
    if not wordpress_id.isdecimal():
        return render(request, "404.html", status=404)
    article = get_object_or_404(Article, wordpress_id=int(wordpress_id))
    save_traffic_data(request, page=article.title)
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
        save_traffic_data(request, page=page.title)
        return page.serve(request)
    article = get_article_by_legacy_slug(slug)
    if article is None:
        raise Http404
    save_traffic_data(request, page=article.title)
    page = ArticlePage.objects.live().filter(wordpress_id=article.wordpress_id).first()
    if page and page.slug != slug:
        return HttpResponsePermanentRedirect(f"/{page.slug}/")
    if page:
        return page.serve(request)
    return render(request, "news/article_detail.html", {"article": article})
