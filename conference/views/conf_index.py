import datetime

from django import shortcuts

from conference.logic import year


def view(request):
    template_path = "conference/conf_index.html"
    context = {
        "page_title": "B1G Conference Apps",
        "meta_title": "B1G Conference Apps",
        "meta_description": "Conference standings, schedules, and tools for Big Ten baseball from IUBase.",
        "spring_year": year.get_spring_year(),
        "this_year": datetime.date.today().year,
    }
    return shortcuts.render(request, template_path, context)
