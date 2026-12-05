from datetime import timedelta

import requests
from django.utils import timezone
from django.utils.html import format_html
from wagtail.embeds.exceptions import EmbedNotFoundException
from wagtail.embeds.finders.oembed import OEmbedFinder


class FlickrShortUrlFinder(OEmbedFinder):
    """Fetch Flickr short-link embeds with an IUBase-specific User-Agent."""

    def __init__(self):
        super().__init__(
            providers=[
                {
                    "endpoint": "https://www.flickr.com/services/oembed/",
                    "urls": [r"^https?://flic\.kr/(?:p|s)/.+$"],
                }
            ]
        )

    def find_embed(self, url, max_width=None, max_height=None):
        endpoint = self._get_endpoint(url)
        if endpoint is None:
            raise EmbedNotFoundException

        params = {"url": url, "format": "json"}
        if max_width:
            params["maxwidth"] = max_width
        if max_height:
            params["maxheight"] = max_height

        try:
            response = requests.get(
                endpoint,
                params=params,
                headers={"User-agent": "IUBase/1.0 (+https://iubase.com)"},
                timeout=10,
            )
            response.raise_for_status()
            oembed = response.json()
        except requests.RequestException as error:
            raise EmbedNotFoundException(f"Request failed: {error}") from error

        if "type" not in oembed:
            raise EmbedNotFoundException("Missing 'type' in response")

        if oembed["type"] == "photo":
            html = format_html('<img src="{}" alt="">', oembed["url"])
        else:
            html = oembed.get("html")

        result = {
            "title": oembed.get("title", "") or "",
            "author_name": oembed.get("author_name", "") or "",
            "provider_name": oembed.get("provider_name", "") or "",
            "type": oembed["type"],
            "thumbnail_url": oembed.get("thumbnail_url"),
            "width": oembed.get("width"),
            "height": oembed.get("height"),
            "html": html,
        }

        try:
            cache_age = int(oembed["cache_age"])
        except (KeyError, TypeError, ValueError):
            pass
        else:
            result["cache_until"] = timezone.now() + timedelta(seconds=cache_age)

        return result
