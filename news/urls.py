from django.urls import path

from news import views

app_name = "news"

urlpatterns = [
    path("news/", views.article_index, name="index"),
    path("", views.wordpress_id_redirect, name="wordpress_id_redirect"),
    path("<str:slug>/", views.article_detail, name="article"),
]
