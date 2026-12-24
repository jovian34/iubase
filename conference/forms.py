from datetime import date
from decimal import Decimal

from django import forms
from conference import models as conf_models
from conference.views import conf_year
from live_game_blog import models as lgb_models


class AddConferenceSeriesForm(forms.Form):
    start_date = forms.DateField(
        label="Series start date",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    home_team = forms.ModelChoiceField(
        queryset=lgb_models.Team.objects.all(),
        label="Home Team",
    )
    away_team = forms.ModelChoiceField(
        queryset=lgb_models.Team.objects.all(),
        label="Away Team",
    )

    def __init__(self, *args, **kwargs):
        spring_year = kwargs.pop("spring_year")
        latest_start_date = conf_models.ConfSeries.objects.filter(
            start_date__year=int(spring_year)
        ).order_by("-start_date").values_list("start_date", flat=True).first()
        if latest_start_date is None:
            latest_start_date = date(int(spring_year), 3, 1)
        conference = conf_models.Conference.objects.get(abbrev="B1G")
        all_conf_teams = conf_models.ConfTeam.objects.filter(conference=conference)
        this_conf_teams = conf_year.get_conf_teams_for_requested_year(
            spring_year, conference, all_conf_teams
        )
        pks = [team.pk for team in this_conf_teams]
        super().__init__(*args, **kwargs)
        self.fields["start_date"].initial = latest_start_date
        self.fields["home_team"].queryset = lgb_models.Team.objects.filter(
            pk__in=pks
        ).order_by("team_name")
        self.fields["away_team"].queryset = lgb_models.Team.objects.filter(
            pk__in=pks
        ).order_by("team_name")


class PickemRegistrationForm(forms.ModelForm):
    agree_to_terms = forms.BooleanField(required=True)
    favorite_team = forms.ModelChoiceField(
        queryset=lgb_models.Team.objects.none(),
        required=False,
        empty_label="No favorite team",
    )

    class Meta:
        model = conf_models.PickemRegisterAnnual
        fields = ("display_name", "favorite_team", "thumbnail", "agree_to_terms")

    def __init__(self, *args, **kwargs):
        spring_year = kwargs.pop("spring_year")
        super().__init__(*args, **kwargs)
        conference = conf_models.Conference.objects.get(abbrev="B1G")
        all_conf_teams = conf_models.ConfTeam.objects.filter(conference=conference)
        season_members = conf_year.get_conf_teams_for_requested_year(
            spring_year, conference, all_conf_teams
        )
        season_member_ids = [team.pk for team in season_members]
        self.fields["favorite_team"].queryset = lgb_models.Team.objects.filter(
            pk__in=season_member_ids
        ).distinct().order_by("team_name")


class EditConferenceSeriesForm(forms.ModelForm):
    start_date = forms.DateField(
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    home_team = forms.ModelChoiceField(queryset=lgb_models.Team.objects.none())
    away_team = forms.ModelChoiceField(queryset=lgb_models.Team.objects.none())
    score_choices = [(Decimal(index) / 2, f"{Decimal(index) / 2:.1f}") for index in range(7)]
    home_wins = forms.TypedChoiceField(choices=score_choices, coerce=Decimal)
    away_wins = forms.TypedChoiceField(choices=score_choices, coerce=Decimal)

    class Meta:
        model = conf_models.ConfSeries
        fields = ("start_date", "home_team", "away_team", "home_wins", "away_wins")

    def __init__(self, *args, **kwargs):
        spring_year = kwargs.pop("spring_year")
        super().__init__(*args, **kwargs)
        conference = conf_models.Conference.objects.get(abbrev="B1G")
        members = conf_models.ConfTeam.objects.filter(conference=conference)
        current_teams = conf_year.get_conf_teams_for_requested_year(
            spring_year, conference, members
        )
        team_queryset = lgb_models.Team.objects.filter(
            pk__in=[team.pk for team in current_teams]
        ).order_by("team_name")
        self.fields["home_team"].queryset = team_queryset
        self.fields["away_team"].queryset = team_queryset
