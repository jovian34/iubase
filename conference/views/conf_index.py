import datetime

from django import shortcuts, urls
from django.utils.http import urlencode

from conference import models as conf_models
from conference.logic import year


def view(request):
    spring_year = year.get_spring_year()
    register_url = urls.reverse("pickem_register", args=[spring_year])
    if not request.user.is_authenticated:
        my_pickem_url = urls.reverse("my_pickem", args=[spring_year])
        pickem_url = f"/accounts/google/login/?{urlencode({'next': my_pickem_url})}"
    elif conf_models.PickemRegisterAnnual.objects.filter(
        user=request.user,
        spring_year=spring_year,
    ).exists():
        pickem_url = urls.reverse("my_pickem", args=[spring_year])
    else:
        pickem_url = register_url

    template_path = "conference/conf_index.html"
    context = {
        "page_title": "B1G Conference Apps",
        "meta_title": "B1G Conference Apps",
        "meta_description": "Conference standings, schedules, and tools for Big Ten baseball from IUBase.",
        "spring_year": spring_year,
        "this_year": datetime.date.today().year,
        "pickem_url": pickem_url,
    }
    return shortcuts.render(request, template_path, context)
