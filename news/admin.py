from django.contrib import admin

from news.models import Article, Category


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "slug",
        "byline",
        "published_at",
        "is_podcast_episode",
        "wordpress_id",
    )
    list_filter = ("is_podcast_episode", "categories", "published_at")
    search_fields = ("title", "slug", "byline", "wordpress_url", "body")
    prepopulated_fields = {"slug": ("title",)}
    ordering = ("-published_at", "title")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    ordering = ("name",)
