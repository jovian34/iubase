import os

from django.contrib import admin
from django.urls import include, path
from django.views.generic import base
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls
from wagtail import urls as wagtail_urls

from django_project import views

WAGTAIL_ADMIN_WORD = os.getenv("WAGTAIL_ADMIN_WORD", "cms").strip("/") or "cms"

urlpatterns = [
    path(
        "wp-content/uploads/<path:media_path>",
        views.legacy_wordpress_media_redirect,
        name="legacy_wordpress_media",
    ),
    path("", views.index, name="index"),
    path("about/", views.about, name="about"),
    path(
        "contact/",
        views.legacy_url_redirect,
        {"destination": "/about/", "page_label": "Contact"},
        name="legacy_contact",
    ),
    path("standings/", views.legacy_standings, name="legacy_standings"),
    path(
        "talking-hoosierbaseball/",
        views.legacy_url_redirect,
        {"destination": "/news/podcasts/", "page_label": "Talking Hoosier Baseball"},
        name="legacy_talking_hoosierbaseball",
    ),
    path(
        "category/talking-hoosierbaseball/",
        views.legacy_url_redirect,
        {"destination": "/news/podcasts/", "page_label": "Podcast Category"},
        name="legacy_podcast_category",
    ),
    path(
        "future-hoosiers/",
        views.legacy_url_redirect,
        {"destination": "/player_tracking/", "page_label": "Future Hoosiers"},
        name="legacy_future_hoosiers",
    ),
    path(
        "hot-corner/",
        views.legacy_url_redirect,
        {"destination": "/player_tracking/", "page_label": "Hot Corner"},
        name="legacy_hot_corner",
    ),
    path(
        "hoosier-baseball-alumni-updated/",
        views.legacy_url_redirect,
        {
            "destination": "/player_tracking/players/",
            "page_label": "Hoosier Baseball Alumni",
        },
        name="legacy_hoosier_baseball_alumni",
    ),
    path(
        "robots.txt",
        base.TemplateView.as_view(
            template_name="robots.txt", content_type="text/plain"
        ),
    ),
    path("index/", include("index.urls")),
    path("accounts/", include("allauth.urls")),
    # path("accounts/", include("django.contrib.auth.urls")),
    path("conference/", include("conference.urls"), name="conference"),
    path("live_game_blog/", include("live_game_blog.urls"), name="live_game_blog"),
    path("player_tracking/", include("player_tracking.urls"), name="player_tracking"),
    path(f"{WAGTAIL_ADMIN_WORD}/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path(
        f"{os.getenv('ADMIN_WORD')}/login/",
        views.django_admin_google_login,
        name="django_admin_google_login",
    ),
    path(f"{os.getenv('ADMIN_WORD')}/", admin.site.urls),
    path("", include("news.urls")),
    path("", include(wagtail_urls)),
]

admin.site.site_header = "apps_iubase"
admin.site.site_title = "apps_iubase"
admin.site.index_title = "apps_iubase"
