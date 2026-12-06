from django.core.management.base import BaseCommand

from news.models import Article
from news.models_wagtail import ArticlePage
from news.services.wagtail_migration import (
    sync_article_to_wagtail,
    sync_live_game_blog_editor_permissions,
)


class Command(BaseCommand):
    help = "Copy imported news articles into the Wagtail page tree."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        articles = Article.objects.order_by("published_at", "id")
        if options["dry_run"]:
            count = articles.count()
            noun = "article" if count == 1 else "articles"
            self.stdout.write(f"{count} {noun} would be synced")
            return

        created = updated = 0
        for article in articles.iterator():
            existed = ArticlePage.objects.filter(
                wordpress_id=article.wordpress_id
            ).exists()
            sync_article_to_wagtail(article)
            if existed:
                updated += 1
            else:
                created += 1
        editor_groups = sync_live_game_blog_editor_permissions()
        self.stdout.write(
            self.style.SUCCESS(
                f"Wagtail pages: {created} created, {updated} updated; "
                f"live game editor groups granted draft access: {editor_groups}"
            )
        )
