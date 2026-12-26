from django.urls import path
from django.views.generic import RedirectView

from index import views

urlpatterns = [
    path("", RedirectView.as_view(url="/", permanent=True), name="index"),
    path("last_months_traffic", views.last_months_traffic, name="last_months_traffic"),
    path(
        "current_months_traffic",
        views.current_months_traffic,
        name="current_months_traffic",
    ),
    # partials
    path(
        "one_days_traffic/<day>/",
        views.one_days_traffic,
        name="one_days_traffic",
    ),
]
