from django import shortcuts, urls
from django.contrib.auth import decorators as auth

from conference import forms as conf_forms
from conference import models as conf_models
from index.views import save_traffic_data


@auth.login_required
def view(request, spring_year):
    template_path = "conference/pickem_register.html"
    registration = conf_models.PickemRegisterAnnual.objects.filter(
        user=request.user,
        spring_year=spring_year,
    ).first()
    if request.method == "POST":
        form = conf_forms.PickemRegistrationForm(
            request.POST,
            request.FILES,
            instance=registration,
            spring_year=spring_year,
        )
        if form.is_valid():
            registration = form.save(commit=False)
            registration.user = request.user
            registration.spring_year = spring_year
            registration.save()
            return shortcuts.redirect(urls.reverse("my_pickem", args=[spring_year]))
    else:
        form = conf_forms.PickemRegistrationForm(
            instance=registration,
            spring_year=spring_year,
        )
    context = {
        "page_title": f"Register for {spring_year} iubase.com B1G Pick'em",
        "spring_year": spring_year,
        "form": form,
    }
    save_traffic_data(request, page=context["page_title"])
    return shortcuts.render(request, template_path, context)
