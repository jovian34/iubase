import pytest
from django.core.management import call_command, CommandError

from news.models import Article


@pytest.mark.django_db
def test_import_wordpress_command_dry_run_reports_without_writing(tmp_path, capsys):
    export = tmp_path / "posts.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><title>Dry run article</title><link>https://iubase.com/dry-run-article/</link>
    <content:encoded><![CDATA[Article body]]></content:encoded>
    <wp:post_id>5001</wp:post_id><wp:post_date>2024-05-02 14:30:00</wp:post_date>
    <wp:post_name>dry-run-article</wp:post_name><wp:status>publish</wp:status>
    <wp:post_type>post</wp:post_type>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    call_command("import_wordpress", str(export), dry_run=True)

    assert Article.objects.count() == 0
    assert "1 post would be imported" in capsys.readouterr().out


@pytest.mark.django_db
def test_import_wordpress_command_imports_posts_and_podcast_feed(tmp_path, capsys):
    export = tmp_path / "posts.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><title>Podcast episode</title><link>https://iubase.com/podcast-episode/</link>
    <content:encoded><![CDATA[Episode body]]></content:encoded>
    <wp:post_id>5002</wp:post_id><wp:post_date>2024-05-02 14:30:00</wp:post_date>
    <wp:post_name>podcast-episode</wp:post_name><wp:status>publish</wp:status>
    <wp:post_type>post</wp:post_type>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )
    feed = tmp_path / "podcast.xml"
    feed.write_text(
        """<?xml version="1.0"?>
<rss><channel><item><title>Podcast episode</title>
  <link>https://iubase.com/podcast-episode/</link>
  <guid isPermaLink="false">feed-guid-5002</guid>
  <enclosure url="https://iubase.com/wp-content/uploads/2024/05/episode.mp3"
    length="123456" type="audio/mpeg" />
</item></channel></rss>""",
        encoding="utf-8",
    )

    call_command("import_wordpress", str(export), podcast_feed=str(feed))

    output = capsys.readouterr().out
    article = Article.objects.get(wordpress_id=5002)
    assert "1 created, 0 updated, 0 skipped" in output
    assert "podcast episodes: 1 imported" in output
    assert article.is_podcast_episode is True
    assert article.podcast_guid == "feed-guid-5002"

    call_command("import_wordpress", str(export), podcast_feed=str(feed))

    assert Article.objects.count() == 1
    assert "0 created, 1 updated, 0 skipped" in capsys.readouterr().out


@pytest.mark.django_db
def test_import_wordpress_command_rejects_malformed_wxr_without_writing(tmp_path):
    export = tmp_path / "malformed.xml"
    export.write_text("<rss><channel><item><title>Incomplete", encoding="utf-8")

    with pytest.raises(CommandError, match="Invalid WXR XML"):
        call_command("import_wordpress", str(export))

    assert Article.objects.count() == 0


@pytest.mark.django_db
def test_import_wordpress_command_dry_run_validates_podcast_feed_without_writing(
    tmp_path, capsys
):
    export = tmp_path / "posts.xml"
    export.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><title>Episode</title><link>https://iubase.com/episode/</link>
    <content:encoded><![CDATA[Body]]></content:encoded>
    <wp:post_id>6001</wp:post_id><wp:post_date>2024-05-02 14:30:00</wp:post_date>
    <wp:post_name>episode</wp:post_name><wp:status>publish</wp:status>
    <wp:post_type>post</wp:post_type>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )
    feed = tmp_path / "podcast.xml"
    feed.write_text(
        """<?xml version="1.0"?><rss><channel><item>
  <title>Episode</title><link>https://iubase.com/episode/</link>
  <enclosure url="https://iubase.com/episode.mp3" length="100" type="audio/mpeg" />
</item></channel></rss>""",
        encoding="utf-8",
    )

    call_command(
        "import_wordpress",
        str(export),
        podcast_feed=str(feed),
        dry_run=True,
    )

    output = capsys.readouterr().out
    assert "1 post would be imported" in output
    assert "Podcast feed import would be performed" in output
    assert Article.objects.count() == 0


@pytest.mark.django_db
def test_import_wordpress_command_imports_tablepress_export(tmp_path, capsys):
    article = Article.objects.create(
        title="Table command article",
        slug="table-command-article",
        body="<p>[table id=12 /]</p>",
        wordpress_url="https://iubase.com/table-command-article/",
        wordpress_id=6012,
    )
    export = tmp_path / "posts.xml"
    export.write_text(
        """<?xml version="1.0"?><rss xmlns:wp="http://wordpress.org/export/1.2/">
<channel></channel></rss>""",
        encoding="utf-8",
    )
    tables = tmp_path / "tables.xml"
    tables.write_text(
        """<?xml version="1.0"?>
<rss xmlns:content="http://purl.org/rss/1.0/modules/content/"
     xmlns:wp="http://wordpress.org/export/1.2/"><channel>
  <item><content:encoded><![CDATA[[["Name"],["IU"]]]]></content:encoded>
    <wp:postmeta><wp:meta_key>_tablepress_export_table_id</wp:meta_key>
      <wp:meta_value>12</wp:meta_value></wp:postmeta>
  </item>
</channel></rss>""",
        encoding="utf-8",
    )

    call_command("import_wordpress", str(export), tablepress_export=str(tables))

    article.refresh_from_db()
    assert "<table" in article.body
    assert "IU" in article.body
    assert "TablePress tables: 1 imported" in capsys.readouterr().out
