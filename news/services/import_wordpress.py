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


def _convert_plain_social_urls(body):
    pattern = re.compile(r"https?://(?:www\.)?(?:twitter\.com|x\.com)/[^\s<>\"']+", re.I)

    def convert_social_url(match):
        url = match.group(0).rstrip(".,;)")
        trailing = match.group(0)[len(url) :]
        embed_markup = _twitter_status_embed_markup(url)
        if embed_markup:
            return f"{embed_markup}{trailing}"
        safe_url = html.escape(url, quote=True)
        return f'<a href="{safe_url}">{safe_url}</a>{trailing}'

    def linkify(match):
        previous_tag_start = body.rfind("<", 0, match.start())
        previous_tag_end = body.rfind(">", 0, match.start())
        if previous_tag_start > previous_tag_end:
            return match.group(0)
        return convert_social_url(match)

    body = pattern.sub(linkify, body)
    return re.sub(r"(?:&nbsp;|\u00a0){2,}", " ", body, flags=re.IGNORECASE)


def _twitter_status_embed_markup(url):
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    if hostname.startswith("www."):
        hostname = hostname[4:]
    if hostname not in {"twitter.com", "x.com"}:
        return None
    if not re.fullmatch(r"/[^/?#]+/status/\d+/?", parsed.path):
        return None

    embed_url = parsed._replace(
        scheme="https",
        netloc=hostname,
        path=parsed.path.rstrip("/"),
        fragment="",
    ).geturl()
    return (
        '<embed embedtype="media" '
        f'url="{html.escape(embed_url, quote=True)}" />'
    )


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


def _convert_wordpress_embed_shortcodes(body):
    shortcode_pattern = re.compile(r"\[embed\]\s*(.*?)\s*\[/embed\]", re.I | re.S)

    def replace_shortcode(match):
        url = html.unescape(match.group(1).strip())
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return match.group(0)
        if parsed.hostname.lower() in {
            "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"
        }:
            return _convert_plain_youtube_urls(url)
        embed_markup = _twitter_status_embed_markup(url)
        if embed_markup:
            return embed_markup
        return f'<a href="{html.escape(url, quote=True)}">{html.escape(url)}</a>'

    return shortcode_pattern.sub(replace_shortcode, body)


def _flickr_cached_image_markup(oembed_html, photo_url):
    link = re.search(r"<a\b[^>]*\bhref=[\"']([^\"']+)[\"'][^>]*>", oembed_html, re.I)
    image = re.search(r"<img\b[^>]*>", oembed_html, re.I)
    if not link or not image:
        return ""

    href = html.unescape(link.group(1))
    parsed_href = urlparse(href)
    if (
        parsed_href.scheme != "https"
        or parsed_href.hostname not in {"flic.kr", "www.flickr.com", "flickr.com"}
        or href != photo_url
    ):
        return ""

    image_attributes = {
        name.lower(): html.unescape(value)
        for name, _, value in re.findall(
            r"([a-zA-Z_:][-a-zA-Z0-9_:]*)\s*=\s*([\"'])(.*?)\2",
            image.group(0),
        )
    }
    src = image_attributes.get("src", "")
    parsed_src = urlparse(src)
    if parsed_src.scheme != "https" or parsed_src.hostname != "live.staticflickr.com":
        return ""

    img_attrs = [
        f'src="{html.escape(src, quote=True)}"',
        f'alt="{html.escape(image_attributes.get("alt", ""), quote=True)}"',
        'loading="lazy"',
    ]
    for dimension in ("width", "height"):
        value = image_attributes.get(dimension, "")
        if value.isdigit() and 0 < int(value) <= 10000:
            img_attrs.append(f'{dimension}="{value}"')

    safe_href = html.escape(href, quote=True)
    return f'<a href="{safe_href}"><img {" ".join(img_attrs)}></a>'


def _convert_wordpress_flickr_embeds(body, oembeds):
    if not oembeds:
        return body

    figure_pattern = re.compile(
        r'<figure\b(?=[^>]*\bis-provider-flickr\b)[^>]*>(.*?)</figure>',
        re.IGNORECASE | re.DOTALL,
    )

    def replace_figure(match):
        contents = match.group(1)
        url_match = re.search(
            r'<div\b[^>]*class=["\'][^"\']*wp-block-embed__wrapper[^"\']*["\'][^>]*>'
            r'\s*(https?://[^\s<]+)\s*</div>',
            contents,
            re.IGNORECASE | re.DOTALL,
        )
        if not url_match:
            return match.group(0)

        photo_url = html.unescape(url_match.group(1).strip())
        photo_url = photo_url.rstrip(".,;)")
        oembed_html = oembeds.get(photo_url)
        image_markup = (
            _flickr_cached_image_markup(oembed_html, photo_url) if oembed_html else ""
        )
        if not image_markup:
            return match.group(0)

        caption_match = re.search(
            r"<figcaption\b[^>]*>(.*?)</figcaption>",
            contents,
            re.IGNORECASE | re.DOTALL,
        )
        caption = ""
        if caption_match:
            caption = re.sub(r"<[^>]*>", "", caption_match.group(1))
            caption = html.escape(html.unescape(caption).strip())
        caption_markup = f"<figcaption>{caption}</figcaption>" if caption else ""
        return f'<figure class="flickr-embed">{image_markup}{caption_markup}</figure>'

    return figure_pattern.sub(replace_figure, body)


def _convert_wordpress_caption_shortcodes(body):
    pattern = re.compile(r"\[caption\b([^\]]*)\](.*?)\[/caption\]", re.I | re.S)

    def replace_caption(match):
        attrs = match.group(1)
        content = match.group(2).strip()
        align_match = re.search(r"\balign\s*=\s*[\"']?(align(?:left|right|center|none))", attrs, re.I)
        align_class = f" {align_match.group(1).lower()}" if align_match else ""
        image_match = re.search(r"<img\b[^>]*>", content, re.I | re.S)
        if not image_match:
            return f'<figure class="wp-caption{align_class}">{content}</figure>'
        image_end = image_match.end()
        image_block = content[:image_end]
        caption = content[image_end:].strip()
        if caption.startswith("</a>"):
            image_block += "</a>"
            caption = caption[4:].strip()
        result = f'<figure class="wp-caption{align_class}">{image_block}'
        if caption:
            result += f"<figcaption>{caption}</figcaption>"
        return result + "</figure>"

    return pattern.sub(replace_caption, body)


def _convert_wordpress_gallery_shortcodes(body, attachments):
    pattern = re.compile(r"\[gallery\b([^\]]*)\]", re.I)

    def replace_gallery(match):
        ids_match = re.search(r"\bids\s*=\s*[\"']?([0-9,\s]+)", match.group(1))
        if not ids_match:
            return match.group(0)
        figures = []
        for attachment_id in ids_match.group(1).split(","):
            attachment = attachments.get(attachment_id.strip())
            if not attachment or not attachment.get("url"):
                continue
            src = attachment["url"].replace(
                WORDPRESS_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX
            ).replace(WORDPRESS_HTTP_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
            title = html.escape(attachment.get("title", ""), quote=True)
            figures.append(
                f'<figure class="wp-gallery-item"><img src="{html.escape(src, quote=True)}" '
                f'alt="{title}" loading="lazy"></figure>'
            )
        if not figures:
            return match.group(0)
        return '<div class="wp-gallery">' + "".join(figures) + "</div>"

    return pattern.sub(replace_gallery, body)


def _strip_heading_attributes(body):
    return re.sub(r"<(h[1-6])\b[^>]*>", r"<\1>", body, flags=re.IGNORECASE)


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
            featured_image_id = ""
            oembeds = {}
            for meta in item.iter():
                if meta.tag.rsplit("}", 1)[-1] != "postmeta":
                    continue
                meta_values = {
                    child.tag.rsplit("}", 1)[-1]: child.text or ""
                    for child in meta
                }
                meta_key = meta_values.get("meta_key", "")
                if meta_key == "_thumbnail_id":
                    featured_image_id = meta_values.get("meta_value", "")
                elif meta_key.startswith("_oembed_") and not meta_key.startswith(
                    "_oembed_time_"
                ):
                    cached_html = meta_values.get("meta_value", "")
                    link = re.search(
                        r"<a\b[^>]*\bhref=[\"'](https?://[^\"']+)[\"']",
                        cached_html,
                        re.IGNORECASE,
                    )
                    if link:
                        photo_url = html.unescape(link.group(1))
                        if urlparse(photo_url).hostname in {
                            "flic.kr",
                            "www.flickr.com",
                            "flickr.com",
                        }:
                            oembeds[photo_url] = cached_html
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
                "featured_image_id": featured_image_id,
                "oembeds": oembeds,
            }
        item.clear()


def iter_wordpress_attachments(xml_path):
    root = parse_wxr_xml(xml_path).getroot()
    for item in root.findall("./channel/item"):
        if item.findtext("wp:post_type", namespaces=WXR_NAMESPACES) != "attachment":
            continue
        yield {
            "id": item.findtext("wp:post_id", namespaces=WXR_NAMESPACES),
            "title": item.findtext("title", default=""),
            "url": item.findtext("wp:attachment_url", namespaces=WXR_NAMESPACES),
        }


def iter_wordpress_posts(xml_path):
    for post in iter_wordpress_records(xml_path):
        if post["status"] == "publish":
            yield {key: value for key, value in post.items() if key != "status"}


def import_wordpress_post(post, attachments=None):
    body = post["body"].replace(WORDPRESS_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
    body = body.replace(WORDPRESS_HTTP_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
    body = _convert_wordpress_flickr_embeds(body, post.get("oembeds", {}))
    body = _convert_wordpress_embed_shortcodes(body)
    body = _convert_plain_youtube_urls(body)
    body = _convert_plain_social_urls(body)
    body = _convert_wordpress_audio_shortcodes(body)
    body = _convert_wordpress_caption_shortcodes(body)
    body = _convert_wordpress_gallery_shortcodes(body, attachments or {})
    body = _strip_heading_attributes(body)
    byline = post.get("byline", "")
    byline_heading = re.search(
        r"<(?P<tag>h[1-6])\b[^>]*>\s*By\s+(?P<author>[^<]+).*?</(?P=tag)\s*>",
        body,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if byline_heading:
        heading_byline = (
            html.unescape(byline_heading.group("author")).split("•", 1)[0].strip()
        )
        if not byline:
            byline = heading_byline
        if byline.casefold() == heading_byline.casefold():
            body = (
                body[: byline_heading.start()]
                + body[byline_heading.end() :]
            )

    if byline:
        plain_byline = re.match(
            r"^\s*By\s+(?P<contents>.*?)(?=<(?:p|h[1-6]|div)\b|$)",
            body,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if plain_byline:
            plain_text = re.sub(r"<[^>]*>", "", plain_byline.group("contents"))
            plain_text = re.sub(r"\s+", " ", html.unescape(plain_text)).strip()
            author_prefix = re.match(
                rf"{re.escape(byline)}(?:$|[\s•])",
                plain_text,
                flags=re.IGNORECASE,
            )
            if author_prefix:
                body = body[plain_byline.end() :]
    featured_image_url = ""
    featured_image = (attachments or {}).get(str(post.get("featured_image_id", "")))
    if featured_image and featured_image.get("url"):
        featured_image_url = featured_image["url"].replace(
            WORDPRESS_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX
        ).replace(WORDPRESS_HTTP_UPLOADS_PREFIX, SPACES_UPLOADS_PREFIX)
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
            "featured_image_url": featured_image_url,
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
    attachments = {item["id"]: item for item in iter_wordpress_attachments(xml_path)}
    for post in iter_wordpress_records(xml_path):
        if post["status"] != "publish":
            results["skipped"] += 1
            continue
        post.pop("status")
        existing_article = Article.objects.filter(wordpress_id=post["id"]).first()
        import_wordpress_post(post, attachments=attachments)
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
