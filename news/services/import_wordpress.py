import io
import html
import re
from pathlib import Path
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify
from xml.etree import ElementTree

from news.models import Article, Category


WORDPRESS_UPLOADS_PREFIX = "https://iubase.com/wp-content/uploads/"
WORDPRESS_HTTP_UPLOADS_PREFIX = "http://iubase.com/wp-content/uploads/"
SPACES_UPLOADS_PREFIX = (
    f"{getattr(settings, 'WORDPRESS_MEDIA_BASE_URL', 'https://adrastea.tor1.cdn.digitaloceanspaces.com')}"
    "/wp-content/uploads/"
)
WXR_NAMESPACES = {
    "content": "http://purl.org/rss/1.0/modules/content/",
    "wp": "http://wordpress.org/export/1.2/",
}
OPTIONAL_WXR_NAMESPACES = {
    "atom": "http://www.w3.org/2005/Atom",
    "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
    "podcast": "https://podcastindex.org/namespace/1.0",
    "rawvoice": "https://blubrry.com/developer/rawvoice-rss/",
}


def _wxr_with_optional_namespace_declarations(xml_path):
    xml_text = Path(xml_path).read_text(encoding="utf-8")
    root_start = re.search(r"<rss\b[^>]*>", xml_text, flags=re.DOTALL)
    if not root_start:
        return xml_text
    root_tag = root_start.group(0)
    declarations = []
    for prefix, namespace in OPTIONAL_WXR_NAMESPACES.items():
        if not re.search(fr"\bxmlns:{prefix}\s*=", root_tag):
            declarations.append(f' xmlns:{prefix}="{namespace}"')
    if declarations:
        xml_text = (
            xml_text[: root_start.end() - 1]
            + "".join(declarations)
            + xml_text[root_start.end() - 1 :]
        )
    return xml_text


def iter_wordpress_records(xml_path):
    xml_text = _wxr_with_optional_namespace_declarations(xml_path)
    for _, item in ElementTree.iterparse(
        io.StringIO(xml_text), events=("end",)
    ):
        if item.tag != "item":
            continue
        post_type = item.findtext("wp:post_type", namespaces=WXR_NAMESPACES)
        status = item.findtext("wp:status", namespaces=WXR_NAMESPACES)
        if post_type == "post":
            yield {
                "status": status,
                "id": int(item.findtext("wp:post_id", namespaces=WXR_NAMESPACES)),
                "title": item.findtext("title", default=""),
                "slug": item.findtext("wp:post_name", namespaces=WXR_NAMESPACES),
                "url": item.findtext("link", default=""),
                "body": item.findtext(
                    "content:encoded", default="", namespaces=WXR_NAMESPACES
                ),
                "published_at": item.findtext(
                    "wp:post_date", namespaces=WXR_NAMESPACES
                ),
                "categories": [
                    category.text or ""
                    for category in item.findall("category")
                    if category.get("domain") == "category"
                ],
            }
        item.clear()


def iter_wordpress_posts(xml_path):
    for post in iter_wordpress_records(xml_path):
        if post["status"] == "publish":
            yield {key: value for key, value in post.items() if key != "status"}


def import_wordpress_post(post):
    body = post["body"].replace(WORDPRESS_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
    body = body.replace(WORDPRESS_HTTP_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
    byline = post.get("byline", "")
    if not byline:
        byline_match = re.search(
            r"<h[1-6]\b[^>]*>\s*By\s+([^<]+)", body, flags=re.IGNORECASE
        )
        if byline_match:
            byline = html.unescape(byline_match.group(1)).split("•", 1)[0].strip()
    published_at = post.get("published_at")
    if isinstance(published_at, str):
        published_at = parse_datetime(published_at)
    if published_at and timezone.is_naive(published_at):
        published_at = timezone.make_aware(published_at, timezone.get_default_timezone())
    article, _ = Article.objects.update_or_create(
        wordpress_id=post["id"],
        defaults={
            "title": post["title"],
            "slug": post["slug"],
            "body": body,
            "wordpress_url": post["url"],
            "published_at": published_at,
            "byline": byline,
        },
    )
    article.categories.set(
        [
            Category.objects.get_or_create(
                slug=slugify(name), defaults={"name": name}
            )[0]
            for name in post.get("categories", [])
        ]
    )
    return article


def import_wordpress_export(xml_path):
    results = {"created": 0, "updated": 0, "skipped": 0}
    for post in iter_wordpress_records(xml_path):
        if post["status"] != "publish":
            results["skipped"] += 1
            continue
        post.pop("status")
        existing_article = Article.objects.filter(wordpress_id=post["id"]).first()
        import_wordpress_post(post)
        results["updated" if existing_article else "created"] += 1
    return results


def import_podcast_feed(xml_path):
    imported = 0
    root = ElementTree.parse(xml_path).getroot()
    for item in root.findall("./channel/item"):
        article = Article.objects.filter(wordpress_url=item.findtext("link", "")).first()
        if not article:
            continue
        enclosure = item.find("enclosure")
        if enclosure is None:
            continue
        audio_url = enclosure.get("url", "").replace(
            WORDPRESS_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX
        )
        audio_url = audio_url.replace(
            WORDPRESS_HTTP_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX
        )
        guid = item.findtext("guid", "")
        duration = item.findtext("itunes:duration", namespaces={
            "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd"
        }) or ""
        article.is_podcast_episode = True
        article.podcast_guid = guid
        article.podcast_audio_url = audio_url
        article.podcast_audio_length = int(enclosure.get("length", "0")) or None
        article.podcast_duration = duration
        article.save(update_fields=[
            "is_podcast_episode",
            "podcast_guid",
            "podcast_audio_url",
            "podcast_audio_length",
            "podcast_duration",
        ])
        imported += 1
    return imported
