from django.urls import path

from news import views

app_name = "news"

urlpatterns = [
    path("news/", views.article_index, name="index"),
    path("feed/podcast/", views.podcast_feed, name="podcast_feed"),
    path("", views.wordpress_id_redirect, name="wordpress_id_redirect"),
    path("<str:slug>/", views.article_detail, name="article"),
]
