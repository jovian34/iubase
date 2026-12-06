from datetime import timedelta
import xml.etree.ElementTree as ElementTree
from unittest.mock import patch

import pytest
from django.utils import timezone
from wagtail.documents import get_document_model
from wagtail.models import Collection, Page

from news.models import Article
from news.models_wagtail import ArticlePage


@pytest.mark.django_db
def test_podcast_feed_serves_published_episodes_with_rss_enclosures(client):
    published_at = timezone.now() - timedelta(days=1)
    episode = Article.objects.create(
        title="Talking Hoosier Baseball episode one",
        slug="talking-hoosier-baseball-episode-one",
        body="<p>Episode description</p>",
        wordpress_url="https://iubase.com/talking-hoosier-baseball-episode-one/",
        wordpress_id=91001,
        published_at=published_at,
        is_podcast_episode=True,
        podcast_guid="episode-guid-91001",
        podcast_audio_url="https://cdn.example/episode-one.mp3",
        podcast_audio_length=123456,
        podcast_duration="12:34",
    )
    Article.objects.create(
        title="Unpublished podcast episode",
        slug="unpublished-podcast-episode",
        body="Draft description",
        wordpress_url="https://iubase.com/unpublished-podcast-episode/",
        wordpress_id=91002,
        is_podcast_episode=True,
        podcast_guid="episode-guid-91002",
        podcast_audio_url="https://cdn.example/draft.mp3",
    )
    Article.objects.create(
        title="Regular news article",
        slug="regular-news-article",
        body="News body",
        wordpress_url="https://iubase.com/regular-news-article/",
        wordpress_id=91003,
        published_at=published_at,
    )

    response = client.get("/feed/podcast/")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/rss+xml")
    root = ElementTree.fromstring(response.content)
    channel = root.find("channel")
    assert channel is not None
    assert channel.findtext("title") == "Talking Hoosier Baseball from iubase.com"
    assert channel.findtext("description") == (
        "Discussions about Indiana University's baseball team"
    )

    items = channel.findall("item")
    assert len(items) == 1
    item = items[0]
    assert item.findtext("title") == episode.title
    assert item.findtext("link") == "https://iubase.com/talking-hoosier-baseball-episode-one/"
    assert item.findtext("guid") == "episode-guid-91001"
    assert item.find("enclosure").attrib == {
        "url": episode.podcast_audio_url,
        "length": "123456",
        "type": "audio/mpeg",
    }
    assert item.findtext("{http://www.itunes.com/dtds/podcast-1.0.dtd}duration") == "12:34"


@pytest.mark.django_db
def test_podcast_feed_includes_episodes_created_directly_in_wagtail(client):
    episode = Page.get_first_root_node().add_child(
        instance=ArticlePage(
            title="Wagtail podcast episode",
            slug="wagtail-podcast-episode",
            body="<p>Episode description</p>",
            published_at=timezone.now(),
            is_podcast_episode=True,
            podcast_guid="wagtail-episode-guid",
            podcast_audio_url="https://cdn.example/wagtail-episode.mp3",
            podcast_audio_length=654321,
            podcast_duration="6:54",
        )
    )
    episode.save_revision().publish()

    response = client.get("/feed/podcast/")

    root = ElementTree.fromstring(response.content)
    item = root.find("channel/item")
    assert item is not None
    assert item.findtext("title") == episode.title
    assert item.findtext("guid") == "wagtail-episode-guid"
    assert item.find("enclosure").get("url") == (
        "https://cdn.example/wagtail-episode.mp3"
    )


@pytest.mark.django_db
def test_uploaded_wagtail_audio_document_supplies_podcast_feed_metadata(client):
    document = get_document_model().objects.create(
        title="New podcast MP3",
        file="documents/new-podcast-episode.mp3",
        file_size=123456,
        collection=Collection.get_first_root_node(),
    )
    with patch(
        "news.models_wagtail._duration_for_document",
        return_value="8:12",
        create=True,
    ):
        episode = Page.get_first_root_node().add_child(
            instance=ArticlePage(
                title="New Wagtail podcast episode",
                slug="new-wagtail-podcast-episode",
                body="<p>Episode notes</p>",
                published_at=timezone.now(),
                is_podcast_episode=True,
                podcast_audio_document=document,
            )
        )
        episode.save_revision().publish()
        episode.refresh_from_db()
        assert episode.podcast_duration == "8:12"
        first_guid = episode.podcast_guid

        episode.title = "Updated Wagtail podcast episode"
        episode.save_revision().publish()
        episode.refresh_from_db()

    article_response = client.get(f"/{episode.slug}/")
    assert article_response.status_code == 200
    assert f'<audio controls preload="none" src="{document.file.url}">'.encode() in (
        article_response.content
    )

    response = client.get("/feed/podcast/")

    root = ElementTree.fromstring(response.content)
    item = root.find("channel/item")
    assert item is not None
    assert item.findtext("title") == episode.title
    assert item.findtext("guid") == first_guid
    assert first_guid
    assert item.find("enclosure").attrib == {
        "url": document.file.url,
        "length": "123456",
        "type": "audio/mpeg",
    }
    assert item.findtext("{http://www.itunes.com/dtds/podcast-1.0.dtd}duration") == "8:12"


@pytest.mark.django_db
def test_podcast_feed_preserves_show_artwork_and_podcast_index_identity(client):
    response = client.get("/feed/podcast/")

    root = ElementTree.fromstring(response.content)
    channel = root.find("channel")
    assert channel is not None
    artwork = channel.find("{http://www.itunes.com/dtds/podcast-1.0.dtd}image")
    assert artwork is not None
    assert artwork.get("href") == (
        "https://adrastea.tor1.cdn.digitaloceanspaces.com/"
        "wp-content/uploads/2025/02/walk-off-square-zoom-1500.jpg"
    )
    assert channel.findtext(
        "{https://podcastindex.org/namespace/1.0}guid"
    ) == "b161a3be-f1ef-5307-96ab-deb17d8d5a28"
