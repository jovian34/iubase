import pytest

from news.models import Article
from news.services.import_wordpress import import_wordpress_post
from news.services.import_wordpress import (
    import_wordpress_export,
    import_tablepress_export,
    import_podcast_feed,
    iter_wordpress_posts,
)


@pytest.mark.django_db
def test_import_wordpress_post_preserves_legacy_identity_and_rewrites_owned_media():
    post = {
        "id": 1056,
        "title": "Imported IUBase article",
        "slug": "imported-iubase-article",
        "url": "https://iubase.com/imported-iubase-article/",
        "body": (
            '<p><img src="https://iubase.com/wp-content/uploads/2024/05/photo.jpg"></p>'
            '<img src="https://external.example/photo.jpg">'
        ),
    }

    article = import_wordpress_post(post)

    assert Article.objects.count() == 1
    assert article.title == "Imported IUBase article"
    assert article.slug == "imported-iubase-article"
    assert article.wordpress_id == 1056
    assert article.wordpress_url == "https://iubase.com/imported-iubase-article/"
    assert (
        "https://adrastea.tor1.cdn.digitaloceanspaces.com/wp-content/uploads/2024/05/photo.jpg"
        in article.body
    )
    assert "https://external.example/photo.jpg" in article.body


@pytest.mark.django_db
def test_import_wordpress_post_preserves_explicit_content_byline():
    article = import_wordpress_post(
        {
            "id": 1058,
            "title": "Article with a byline",
            "slug": "article-with-a-byline",
            "url": "https://iubase.com/article-with-a-byline/",
            "body": "By Carl James @jovian34 August 19th, 2026<p>Article</p>",
            "byline": "Carl James",
        }
    )

    assert article.byline == "Carl James"
    assert article.body == "<p>Article</p>"


@pytest.mark.django_db
def test_import_wordpress_post_accepts_long_legacy_slug():
    slug = "a-legacy-wordpress-post-slug-that-is-longer-than-fifty-characters"
    article = import_wordpress_post(
        {
            "id": 1059,
            "title": "Long slug article",
            "slug": slug,
            "url": f"https://iubase.com/{slug}/",
            "body": "Article body",
        }
    )

    assert article.slug == slug


@pytest.mark.django_db
def test_import_wordpress_post_rewrites_http_and_https_upload_urls():
    article = import_wordpress_post(
        {
            "id": 1060,
            "title": "Mixed scheme media article",
            "slug": "mixed-scheme-media-article",
            "url": "https://iubase.com/mixed-scheme-media-article/",
            "body": (
                '<img src="http://iubase.com/wp-content/uploads/a.jpg">'
                '<img src="https://iubase.com/wp-content/uploads/b.jpg">'
            ),
        }
    )

    assert "http://iubase.com/wp-content/uploads/" not in article.body
    assert article.body.count(
        "https://adrastea.tor1.cdn.digitaloceanspaces.com/wp-content/uploads/"
    ) == 2


@pytest.mark.django_db
def test_import_extracts_leading_wordpress_byline_from_heading():
    article = import_wordpress_post(
        {
            "id": 1061,
            "title": "Byline article",
            "slug": "byline-article",
            "url": "https://iubase.com/byline-article/",
            "body": (
                '<h3>Story summary</h3>'
                '<h6>By Carl James <a href="https://x.com/jovian34">@jovian34</a> '
                "August 19th, 2026</h6><p>Story text</p>"
            ),
        }
    )

    assert article.byline == "Carl James"
    assert article.body == "<h3>Story summary</h3><p>Story text</p>"


@pytest.mark.django_db
def test_import_does_not_treat_photo_credit_as_article_byline():
    article = import_wordpress_post(
        {
            "id": 1062,
            "title": "Photo credit article",
            "slug": "photo-credit-article",
            "url": "https://iubase.com/photo-credit-article/",
            "body": '<p>Opening story text.</p><figcaption>Photo by Lisa Bradley</figcaption>',
        }
    )

    assert article.byline == ""


@pytest.mark.django_db
def test_import_stops_byline_before_bullet_separator():
    article = import_wordpress_post(
        {
            "id": 1063,
            "title": "Byline with separator",
            "slug": "byline-with-separator",
            "url": "https://iubase.com/byline-with-separator/",
            "body": (
                "<h3>By Carl James •&nbsp; "
                '<a href="https://x.com/jovian34">@jovian34</a> July 1, 2026</h3>'
            ),
        }
    )

    assert article.byline == "Carl James"


@pytest.mark.django_db
def test_import_converts_plain_youtube_url_to_embed():
    article = import_wordpress_post(
        {
            "id": 1064,
            "title": "YouTube link article",
            "slug": "youtube-link-article",
            "url": "https://iubase.com/youtube-link-article/",
            "body": (
                '<p>Watch this: https://www.youtube.com/watch?v=abc123_XYz0</p>'
                '<p>More info: https://example.com/story</p>'
            ),
        }
    )

    assert '<iframe src="https://www.youtube.com/embed/abc123_XYz0"' in article.body
    assert 'referrerpolicy="strict-origin-when-cross-origin"' in article.body
    assert "https://example.com/story" in article.body


@pytest.mark.django_db
def test_import_converts_existing_youtube_iframe_to_embed_with_referrer_policy():
    article = import_wordpress_post(
        {
            "id": 1065,
            "title": "YouTube iframe article",
            "slug": "youtube-iframe-article",
            "url": "https://iubase.com/youtube-iframe-article/",
            "body": (
                '<p>Watch the clip:</p><iframe src="https://www.youtube.com/embed/abc123_XYz0?rel=0" '
                'title="YouTube video"></iframe>'
            ),
        }
    )

    assert '<iframe src="https://www.youtube.com/embed/abc123_XYz0"' in article.body
    assert 'referrerpolicy="strict-origin-when-cross-origin"' in article.body


@pytest.mark.django_db
def test_import_converts_youtube_url_to_iframe_with_referrer_policy():
    article = import_wordpress_post(
        {
            "id": 1070,
            "title": "YouTube embed policy article",
            "slug": "youtube-embed-policy-article",
            "url": "https://iubase.com/youtube-embed-policy-article/",
            "body": "<p>https://youtu.be/abc123_XYz0</p>",
        }
    )

    assert '<iframe src="https://www.youtube.com/embed/abc123_XYz0"' in article.body
    assert 'referrerpolicy="strict-origin-when-cross-origin"' in article.body
    assert "<a href=" not in article.body


@pytest.mark.django_db
def test_import_converts_existing_youtube_iframe_with_referrer_policy():
    article = import_wordpress_post(
        {
            "id": 1071,
            "title": "Existing YouTube embed policy article",
            "slug": "existing-youtube-embed-policy-article",
            "url": "https://iubase.com/existing-youtube-embed-policy-article/",
            "body": '<iframe src="https://www.youtube.com/embed/abc123_XYz0?rel=0"></iframe>',
        }
    )

    assert '<iframe src="https://www.youtube.com/embed/abc123_XYz0"' in article.body
    assert 'referrerpolicy="strict-origin-when-cross-origin"' in article.body
    assert "<a href=" not in article.body


@pytest.mark.django_db
def test_import_converts_wordpress_audio_shortcode_to_native_player():
    article = import_wordpress_post(
        {
            "id": 1072,
            "title": "Audio shortcode article",
            "slug": "audio-shortcode-article",
            "url": "https://iubase.com/audio-shortcode-article/",
            "body": (
                '[audio mp3="http://iubase.com/wp-content/uploads/2018/02/episode.mp3"]'
            ),
        }
    )

    assert "<audio controls" in article.body
    assert (
        "https://adrastea.tor1.cdn.digitaloceanspaces.com/wp-content/uploads/2018/02/episode.mp3"
        in article.body
    )
    assert "[audio" not in article.body


@pytest.mark.django_db
def test_import_converts_flickr_gutenberg_embed_using_oembed_cache():
    photo_url = "https://flic.kr/p/2r3Vv24"
    image_url = "https://live.staticflickr.com/65535/54510683289_c9629955cd_c.jpg"
    article = import_wordpress_post(
        {
            "id": 2098,
            "title": "Article with a Flickr photo",
            "slug": "article-with-flickr-photo",
            "url": "https://iubase.com/article-with-flickr-photo/",
            "body": (
                '<!-- wp:embed {"url":"https://flic.kr/p/2r3Vv24",'
                '"type":"photo","providerNameSlug":"flickr","responsive":true} -->'
                '<figure class="wp-block-embed is-type-photo is-provider-flickr '
                'wp-block-embed-flickr"><div class="wp-block-embed__wrapper">'
                'https://flic.kr/p/2r3Vv24</div>'
                '<figcaption class="wp-element-caption">'
                'First Baseman Jake Hanley at Bart Kaufman Field, 2025'
                '</figcaption></figure><!-- /wp:embed -->'
            ),
            "oembeds": {
                photo_url: (
                    f'<a href="{photo_url}"><img src="{image_url}" '
                    'alt="S1200024" width="800" height="450" /></a>'
                )
            },
        }
    )

    assert f'<a href="{photo_url}">' in article.body
    assert f'<img src="{image_url}"' in article.body
    assert "First Baseman Jake Hanley at Bart Kaufman Field, 2025" in article.body
    assert "wp-block-embed__wrapper" not in article.body
    assert f">{photo_url}<" not in article.body


@pytest.mark.django_db
def test_import_converts_wordpress_caption_shortcode_to_figure():
    article = import_wordpress_post(
        {
            "id": 1075,
            "title": "Caption shortcode article",
            "slug": "caption-shortcode-article",
            "url": "https://iubase.com/caption-shortcode-article/",
            "body": (
                '[caption id="attachment_1" align="aligncenter" width="640"]'
                '<img src="http://iubase.com/wp-content/uploads/2020/01/photo.jpg" '
                'alt="Team photo" width="640"> Team photo caption[/caption]'
            ),
        }
    )

    assert '<figure class="wp-caption aligncenter">' in article.body
    assert '<figcaption>Team photo caption</figcaption>' in article.body
    assert "[caption" not in article.body
    assert "[/caption]" not in article.body
    assert "https://adrastea.tor1.cdn.digitaloceanspaces.com/wp-content/uploads/2020/01/photo.jpg" in article.body


@pytest.mark.django_db
def test_import_converts_gallery_shortcode_using_attachment_records(tmp_path):
    from news.services.import_wordpress import import_wordpress_export

    export = tmp_path / "posts-and-attachments.xml"
    export.write_text(
        r"""<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><title>Gallery photo</title><link>https://iubase.com/?attachment_id=801</link>
    <wp:post_id>801</wp:post_id><wp:post_type>attachment</wp:post_type>
    <wp:attachment_url>https://iubase.com/wp-content/uploads/2020/01/gallery-photo.jpg</wp:attachment_url>
  </item>
  <item><title>Gallery article</title><link>https://iubase.com/gallery-article/</link>
    <content:encoded><![CDATA[<p>Photos:</p>[gallery ids="801,802"]]]></content:encoded>
    <wp:post_id>800</wp:post_id><wp:post_date>2020-01-10 12:00:00</wp:post_date>
    <wp:post_name>gallery-article</wp:post_name><wp:status>publish</wp:status>
    <wp:post_type>post</wp:post_type>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    import_wordpress_export(export)
    article = Article.objects.get(wordpress_id=800)

    assert "[gallery" not in article.body
    assert "https://adrastea.tor1.cdn.digitaloceanspaces.com/wp-content/uploads/2020/01/gallery-photo.jpg" in article.body
    assert "gallery-photo.jpg" in article.body


@pytest.mark.django_db
def test_import_removes_closing_audio_shortcode_after_native_player():
    article = import_wordpress_post(
        {
            "id": 1073,
            "title": "Paired audio shortcode article",
            "slug": "paired-audio-shortcode-article",
            "url": "https://iubase.com/paired-audio-shortcode-article/",
            "body": (
                '[audio mp3="http://iubase.com/wp-content/uploads/2018/02/episode.mp3"]'
                "[/audio]"
            ),
        }
    )

    assert "<audio controls" in article.body
    assert "[/audio]" not in article.body


@pytest.mark.django_db
def test_import_converts_youtube_embed_shortcode_without_leaving_wrappers():
    article = import_wordpress_post(
        {
            "id": 1074,
            "title": "Embed shortcode article",
            "slug": "embed-shortcode-article",
            "url": "https://iubase.com/embed-shortcode-article/",
            "body": "[embed]https://www.youtube.com/watch?v=abc123_XYz0[/embed]",
        }
    )

    assert '<iframe src="https://www.youtube.com/embed/abc123_XYz0"' in article.body
    assert "[embed]" not in article.body
    assert "[/embed]" not in article.body


@pytest.mark.django_db
def test_import_converts_plain_twitter_status_url_to_wagtail_embed():
    article = import_wordpress_post(
        {
            "id": 1076,
            "title": "Plain social link article",
            "slug": "plain-social-link-article",
            "url": "https://iubase.com/plain-social-link-article/",
            "body": (
                "Postgame Media &nbsp; "
                "https://twitter.com/iubase17/status/1289378072224043008?s=21"
                " and surrounding text."
            ),
        }
    )

    assert (
        '<embed embedtype="media" '
        'url="https://twitter.com/iubase17/status/1289378072224043008?s=21" />'
    ) in article.body
    assert " and surrounding text." in article.body


@pytest.mark.django_db
def test_import_converts_twitter_embed_shortcode_to_wagtail_embed():
    article = import_wordpress_post(
        {
            "id": 1078,
            "title": "Twitter embed shortcode article",
            "slug": "twitter-embed-shortcode-article",
            "url": "https://iubase.com/twitter-embed-shortcode-article/",
            "body": "[embed]https://x.com/iubase17/status/1289378072224043008[/embed]",
        }
    )

    assert article.body == (
        '<embed embedtype="media" '
        'url="https://x.com/iubase17/status/1289378072224043008" />'
    )


@pytest.mark.django_db
def test_import_keeps_twitter_profile_urls_as_links():
    article = import_wordpress_post(
        {
            "id": 1079,
            "title": "Twitter profile link article",
            "slug": "twitter-profile-link-article",
            "url": "https://iubase.com/twitter-profile-link-article/",
            "body": "Follow https://x.com/iubase17 for updates.",
        }
    )

    assert '<a href="https://x.com/iubase17">https://x.com/iubase17</a>' in article.body


@pytest.mark.django_db
def test_import_removes_wordpress_heading_classes_and_inline_styles():
    article = import_wordpress_post(
        {
            "id": 1077,
            "title": "Styled heading article",
            "slug": "styled-heading-article",
            "url": "https://iubase.com/styled-heading-article/",
            "body": (
                '<h3 class="wp-block-heading is-style-default has-light-gray-color '
                'has-text-color has-background" style="background-color:#880000">'
                "Jeff Mercer discusses Hogan Denny's status.</h3>"
            ),
        }
    )

    assert "<h3>Jeff Mercer discusses Hogan Denny's status.</h3>" in article.body
    assert "class=\"wp-block-heading" not in article.body
    assert "background-color" not in article.body


@pytest.mark.django_db
def test_import_preserves_featured_image_from_attachment_mapping():
    article = import_wordpress_post(
        {
            "id": 1078,
            "title": "Featured image article",
            "slug": "featured-image-article",
            "url": "https://iubase.com/featured-image-article/",
            "body": "Article body",
            "featured_image_id": "9001",
        },
        attachments={
            "9001": {
                "id": "9001",
                "title": "Featured Hoosiers",
                "url": "http://iubase.com/wp-content/uploads/2020/01/featured.jpg",
            }
        },
    )

    assert article.featured_image_url == (
        "https://adrastea.tor1.cdn.digitaloceanspaces.com/wp-content/uploads/2020/01/featured.jpg"
    )


@pytest.mark.django_db
def test_import_wordpress_post_preserves_publication_date_and_categories():
    article = import_wordpress_post(
        {
            "id": 1057,
            "title": "A categorized article",
            "slug": "categorized-article",
            "url": "https://iubase.com/categorized-article/",
            "body": "Article body",
            "published_at": "2024-05-02 14:30:00",
            "categories": ["Blog", "Hot Corner"],
        }
    )

    assert article.published_at.isoformat() == "2024-05-02T14:30:00-04:00"
    assert list(article.categories.order_by("name").values_list("name", flat=True)) == [
        "Blog",
        "Hot Corner",
    ]


def test_iter_wordpress_posts_reads_wxr_and_skips_non_post_content(tmp_path):
    export = tmp_path / "posts.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><title>Sample article</title><link>https://iubase.com/sample/</link>
    <content:encoded><![CDATA[<p>Body</p>]]></content:encoded>
    <wp:post_id>1056</wp:post_id><wp:post_date>2024-05-02 14:30:00</wp:post_date>
    <wp:post_name>sample</wp:post_name><wp:status>publish</wp:status>
    <wp:post_type>post</wp:post_type>
    <category domain="category" nicename="blog"><![CDATA[Blog]]></category>
  </item>
  <item><title>Image attachment</title><link>https://iubase.com/image.jpg</link>
    <wp:post_id>1057</wp:post_id><wp:post_type>attachment</wp:post_type>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    posts = list(iter_wordpress_posts(export))

    assert posts == [
        {
            "id": 1056,
            "title": "Sample article",
            "slug": "sample",
            "url": "https://iubase.com/sample/",
            "body": "<p>Body</p>",
            "published_at": "2024-05-02 14:30:00",
            "categories": ["Blog"],
            "featured_image_id": "",
            "oembeds": {},
        }
    ]


def test_iter_wordpress_posts_extracts_flickr_oembed_cache(tmp_path):
    export = tmp_path / "flickr-post.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><title>Flickr article</title><link>https://iubase.com/flickr-article/</link>
    <content:encoded><![CDATA[<p>Body</p>]]></content:encoded>
    <wp:post_id>2099</wp:post_id><wp:post_name>flickr-article</wp:post_name>
    <wp:status>publish</wp:status><wp:post_type>post</wp:post_type>
    <wp:postmeta><wp:meta_key>_oembed_abc123</wp:meta_key>
    <wp:meta_value><![CDATA[<a href="https://flic.kr/p/2r3Vv24"><img src="https://live.staticflickr.com/65535/photo.jpg" alt="Flickr photo" /></a>]]></wp:meta_value>
    </wp:postmeta>
    <wp:postmeta><wp:meta_key>_oembed_time_abc123</wp:meta_key>
      <wp:meta_value>1770583093</wp:meta_value>
    </wp:postmeta>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    posts = list(iter_wordpress_posts(export))

    assert posts[0]["oembeds"] == {
        "https://flic.kr/p/2r3Vv24": (
            '<a href="https://flic.kr/p/2r3Vv24">'
            '<img src="https://live.staticflickr.com/65535/photo.jpg" '
            'alt="Flickr photo" /></a>'
        )
    }


def test_iter_wordpress_posts_handles_undeclared_podcast_prefixes(tmp_path):
    export = tmp_path / "posts-with-feed-metadata.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <itunes:author>Talking Hoosier Baseball</itunes:author>
  <item><title>Sample episode</title><link>https://iubase.com/sample-episode/</link>
    <content:encoded><![CDATA[<p>Body</p>]]></content:encoded>
    <wp:post_id>2056</wp:post_id><wp:post_date>2024-05-02 14:30:00</wp:post_date>
    <wp:post_name>sample-episode</wp:post_name><wp:status>publish</wp:status>
    <wp:post_type>post</wp:post_type>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    posts = list(iter_wordpress_posts(export))

    assert len(posts) == 1
    assert posts[0]["id"] == 2056
    assert posts[0]["title"] == "Sample episode"


@pytest.mark.django_db
def test_import_wordpress_export_imports_published_posts_and_is_repeatable(tmp_path):
    export = tmp_path / "posts.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><title>First post</title><link>https://iubase.com/first-post/</link>
    <content:encoded><![CDATA[First body]]></content:encoded>
    <wp:post_id>3001</wp:post_id><wp:post_date>2024-05-02 14:30:00</wp:post_date>
    <wp:post_name>first-post</wp:post_name><wp:status>publish</wp:status>
    <wp:post_type>post</wp:post_type>
  </item>
  <item><title>Draft post</title><link>https://iubase.com/draft-post/</link>
    <wp:post_id>3002</wp:post_id><wp:post_name>draft-post</wp:post_name>
    <wp:status>draft</wp:status><wp:post_type>post</wp:post_type>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    first_run = import_wordpress_export(export)
    second_run = import_wordpress_export(export)

    assert first_run == {"created": 1, "updated": 0, "skipped": 1}
    assert second_run == {"created": 0, "updated": 1, "skipped": 1}
    assert Article.objects.count() == 1
    assert Article.objects.get().wordpress_id == 3001


@pytest.mark.django_db
def test_import_podcast_feed_attaches_enclosure_metadata_to_matching_article(tmp_path):
    article = Article.objects.create(
        title="Talking Hoosier Baseball Episode",
        slug="talking-hoosier-baseball-episode",
        body="Episode body",
        wordpress_url="https://iubase.com/talking-hoosier-baseball-episode/",
        wordpress_id=4001,
    )
    feed = tmp_path / "podcast.xml"
    feed.write_text(
        """<?xml version="1.0"?>
<rss xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel>
  <item><title>Talking Hoosier Baseball Episode</title>
    <link>https://iubase.com/talking-hoosier-baseball-episode/</link>
    <guid isPermaLink="false">episode-guid-4001</guid>
    <pubDate>Thu, 02 May 2024 14:30:00 +0000</pubDate>
    <enclosure url="https://iubase.com/wp-content/uploads/2024/05/episode.mp3"
      length="123456" type="audio/mpeg" />
    <itunes:duration>12:34</itunes:duration>
    <description>Episode description</description>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    imported = import_podcast_feed(feed)

    article.refresh_from_db()
    assert imported == 1
    assert article.is_podcast_episode is True
    assert article.podcast_guid == "episode-guid-4001"
    assert article.podcast_audio_url == (
        "https://adrastea.tor1.cdn.digitaloceanspaces.com/wp-content/uploads/2024/05/episode.mp3"
    )
    assert article.podcast_audio_length == 123456
    assert article.podcast_duration == "12:34"


@pytest.mark.django_db
def test_tablepress_export_import_maps_shortcode_to_rendered_table(tmp_path):
    article = import_wordpress_post(
        {
            "id": 1066,
            "title": "Table article",
            "slug": "table-article",
            "url": "https://iubase.com/table-article/",
            "body": "<p>Records:</p><p>[table id=9 /]</p>",
        }
    )
    export = tmp_path / "tables.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <itunes:author>Podcast metadata prefix</itunes:author>
  <item><title>Schedule</title><content:encoded><![CDATA[[["Date","Opponent"],["4/1","Ohio State"]]]]></content:encoded>
    <wp:post_type>tablepress_table</wp:post_type>
    <wp:postmeta><wp:meta_key>_tablepress_export_table_id</wp:meta_key>
      <wp:meta_value>9</wp:meta_value></wp:postmeta>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    import_tablepress_export(export)
    article.refresh_from_db()

    assert "<table" in article.body
    assert "Ohio State" in article.body
    assert "[table id=9 /]" not in article.body


@pytest.mark.django_db
def test_tablepress_cell_renders_image_markup_and_discards_comments(tmp_path):
    article = import_wordpress_post(
        {
            "id": 1068,
            "title": "Table image article",
            "slug": "table-image-article",
            "url": "https://iubase.com/table-image-article/",
            "body": "[table id=10 /]",
        }
    )
    export = tmp_path / "tables.xml"
    export.write_text(
        r"""<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><content:encoded><![CDATA[[["Team","Logo"],["IU","<!-- logo -->&lt;img src=\"https://example.com/iu.png\" alt=\"IU\"&gt;"]]]]></content:encoded>
    <wp:postmeta><wp:meta_key>_tablepress_export_table_id</wp:meta_key>
      <wp:meta_value>10</wp:meta_value></wp:postmeta>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    import_tablepress_export(export)
    article.refresh_from_db()

    assert '<img src="https://example.com/iu.png" alt="IU">' in article.body
    assert "&lt;img" not in article.body
    assert "<!-- logo -->" not in article.body


@pytest.mark.django_db
def test_tablepress_cell_preserves_simple_image_border_style(tmp_path):
    article = import_wordpress_post(
        {
            "id": 1069,
            "title": "Table styled image article",
            "slug": "table-styled-image-article",
            "url": "https://iubase.com/table-styled-image-article/",
            "body": "[table id=11 /]",
        }
    )
    export = tmp_path / "tables.xml"
    export.write_text(
        r"""<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><content:encoded><![CDATA[[["Logo"],["&lt;img src=\"https://example.com/iu.png\" style=\"border: 5px solid green\"&gt;"]]]]></content:encoded>
    <wp:postmeta><wp:meta_key>_tablepress_export_table_id</wp:meta_key>
      <wp:meta_value>11</wp:meta_value></wp:postmeta>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    import_tablepress_export(export)
    article.refresh_from_db()

    assert 'style="border: 5px solid green"' in article.body
