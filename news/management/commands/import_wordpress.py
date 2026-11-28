from django.core.management.base import BaseCommand, CommandError
from xml.etree.ElementTree import ParseError

from news.services.import_wordpress import (
    import_podcast_feed,
    import_wordpress_export,
    iter_wordpress_posts,
)


class Command(BaseCommand):
    help = "Import WordPress WXR posts and an optional podcast RSS feed."

    def add_arguments(self, parser):
        parser.add_argument("wxr_path")
        parser.add_argument("--podcast-feed")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        wxr_path = options["wxr_path"]
        podcast_feed = options["podcast_feed"]
        try:
            post_count = sum(1 for _ in iter_wordpress_posts(wxr_path))
            if podcast_feed:
                from xml.etree import ElementTree

                ElementTree.parse(podcast_feed)
        except OSError as error:
            raise CommandError(f"Cannot read WordPress export: {error}") from error
        except ParseError as error:
            raise CommandError(f"Invalid WXR XML: {error}") from error

        if options["dry_run"]:
            self.stdout.write(f"{post_count} post would be imported")
            if podcast_feed:
                self.stdout.write("Podcast feed import would be performed")
            return

        results = import_wordpress_export(wxr_path)
        podcast_count = import_podcast_feed(podcast_feed) if podcast_feed else 0
        self.stdout.write(
            self.style.SUCCESS(
                f"Posts: {results['created']} created, {results['updated']} updated, "
                f"{results['skipped']} skipped; podcast episodes: {podcast_count} imported"
            )
        )
