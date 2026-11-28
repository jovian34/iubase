import pytest

from news.models import Article
from news.services.import_wordpress import import_wordpress_post
from news.services.import_wordpress import (
    import_wordpress_export,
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
        }
    ]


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
