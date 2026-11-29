import io
import html
import json
import re
import shlex
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse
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


class _SafeTableCellParser(HTMLParser):
    allowed_tags = {"a", "b", "br", "em", "i", "img", "strong"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.allowed_tags:
            return
        safe_attrs = []
        for name, value in attrs:
            if name == "style" and tag == "img":
                border = re.fullmatch(
                    r"\s*border\s*:\s*(\d{1,2}px)\s+(solid|dashed|dotted)\s+"
                    r"(#[0-9a-fA-F]{3,6}|[a-zA-Z]+)\s*;?\s*",
                    value or "",
                )
                named_colors = {
                    "black", "white", "red", "green", "blue", "aqua", "orange",
                    "yellow", "gray", "grey", "purple", "maroon", "navy",
                }
                color = border.group(3).lower() if border else ""
                valid_color = color in named_colors or bool(
                    re.fullmatch(r"#[0-9a-f]{3}(?:[0-9a-f]{3})?", color)
                )
                if border and int(border.group(1)[:-2]) <= 10 and valid_color:
                    safe_attrs.append(
                        f' style="border: {border.group(1)} {border.group(2)} {color}"'
                    )
                continue
            if name not in {"alt", "href", "src", "title", "width", "height"}:
                continue
            if name in {"src", "href"} and not value.startswith(("https://", "http://")):
                continue
            safe_attrs.append(f' {name}="{html.escape(value, quote=True)}"')
        self.parts.append(f"<{tag}{''.join(safe_attrs)}>")

    def handle_endtag(self, tag):
        if tag in self.allowed_tags and tag != "br" and tag != "img":
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        self.parts.append(html.escape(data))


def _safe_table_cell_html(value):
    parser = _SafeTableCellParser()
    value = str(value).replace(WORDPRESS_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
    value = value.replace(WORDPRESS_HTTP_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
    parser.feed(html.unescape(value))
    return "".join(parser.parts)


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


def parse_wxr_xml(xml_path):
    return ElementTree.parse(io.StringIO(_wxr_with_optional_namespace_declarations(xml_path)))


def _youtube_watch_url(url):
    url = url.group(0) if hasattr(url, "group") else url
    url = url.rstrip(".,;)")
    parsed = urlparse(url)
    if parsed.hostname in {"youtu.be", "www.youtu.be"}:
        video_id = parsed.path.strip("/").split("/")[0]
    elif parsed.hostname in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif parsed.path.startswith("/shorts/") or parsed.path.startswith("/embed/"):
            video_id = parsed.path.split("/")[2]
        else:
            return url
    else:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
        return None
    return f"https://www.youtube.com/watch?v={video_id}"


def _youtube_embed_markup(watch_url):
    video_id = parse_qs(urlparse(watch_url).query).get("v", [""])[0]
    return (
        f'<iframe src="https://www.youtube.com/embed/{video_id}" '
        'title="YouTube video" loading="lazy" '
        'referrerpolicy="strict-origin-when-cross-origin" '
        'allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" '
        'allowfullscreen></iframe>'
    )


def _convert_plain_youtube_urls(body):
    def convert(match):
        previous_tag_start = body.rfind("<", 0, match.start())
        previous_tag_end = body.rfind(">", 0, match.start())
        if previous_tag_start > previous_tag_end:
            return match.group(0)
        original_url = match.group(0).rstrip(".,;)")
        watch_url = _youtube_watch_url(match.group(0))
        if not watch_url:
            return match.group(0)
        trailing = match.group(0)[len(original_url) :]
        return f"{_youtube_embed_markup(watch_url)}{trailing}"

    body = re.sub(
        r"https?://(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/[^\s<>\"']+",
        convert,
        body,
    )
    iframe_pattern = re.compile(r'<iframe\b[^>]*\bsrc=["\']([^"\']+)["\'][^>]*>.*?</iframe>', re.I | re.S)

    def replace_iframe(match):
        watch_url = _youtube_watch_url(match.group(1))
        return _youtube_embed_markup(watch_url) if watch_url else match.group(0)

    return iframe_pattern.sub(replace_iframe, body)


def _convert_wordpress_audio_shortcodes(body):
    shortcode_pattern = re.compile(r"\[audio\s+([^\]]+)\]", re.IGNORECASE)

    def replace_shortcode(match):
        attrs = {}
        for token in shlex.split(match.group(1)):
            if "=" in token:
                name, value = token.split("=", 1)
                attrs[name] = value
        audio_url = attrs.get("mp3") or attrs.get("src")
        if not audio_url:
            return match.group(0)
        audio_url = audio_url.replace(WORDPRESS_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
        audio_url = audio_url.replace(
            WORDPRESS_HTTP_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX
        )
        if urlparse(audio_url).scheme != "https":
            return match.group(0)
        escaped_url = html.escape(audio_url, quote=True)
        return (
            f'<audio controls preload="none" src="{escaped_url}">'
            f'<a href="{escaped_url}">Download audio</a></audio>'
        )

    body = shortcode_pattern.sub(replace_shortcode, body)
    return re.sub(r"\s*\[/audio\]", "", body, flags=re.IGNORECASE)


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
    body = _convert_plain_youtube_urls(body)
    body = _convert_wordpress_audio_shortcodes(body)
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


def import_tablepress_export(xml_path):
    imported = 0
    root = parse_wxr_xml(xml_path).getroot()
    for item in root.findall("./channel/item"):
        table_id = None
        for meta in item.iter():
            if meta.tag.rsplit("}", 1)[-1] != "postmeta":
                continue
            values = {
                child.tag.rsplit("}", 1)[-1]: child.text or ""
                for child in meta
            }
            if values.get("meta_key") == "_tablepress_export_table_id":
                table_id = values.get("meta_value")
                break
        if not table_id:
            continue
        raw = next(
            (
                child.text or ""
                for child in item
                if child.tag.rsplit("}", 1)[-1] == "encoded"
            ),
            "",
        )
        try:
            rows = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            continue
        if not isinstance(rows, list):
            continue
        rendered = ["<table class=\"imported-tablepress-table\"><tbody>"]
        for row_index, row in enumerate(rows):
            if not isinstance(row, list):
                continue
            cell_tag = "th" if row_index == 0 else "td"
            rendered.append("<tr>")
            rendered.extend(
                f"<{cell_tag}>{_safe_table_cell_html(cell)}</{cell_tag}>"
                for cell in row
            )
            rendered.append("</tr>")
        rendered.append("</tbody></table>")
        table_html = "".join(rendered)
        shortcode = re.compile(
            rf"\[table\s+id\s*=\s*[\"']?{re.escape(str(table_id))}[\"']?\s*/?\]",
            flags=re.IGNORECASE,
        )
        updated = 0
        for article in Article.objects.all().only("id", "body").iterator():
            updated_body = shortcode.sub(table_html, article.body)
            if updated_body != article.body:
                Article.objects.filter(pk=article.pk).update(body=updated_body)
                updated += 1
        imported += 1 if updated else 0
    return imported
