from django.urls import path

from news import views

app_name = "news"

urlpatterns = [
    path("", views.wordpress_id_redirect, name="wordpress_id_redirect"),
    path("<slug:slug>/", views.article_detail, name="article"),
]
