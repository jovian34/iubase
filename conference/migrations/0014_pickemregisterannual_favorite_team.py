import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("conference", "0013_alter_pick_pick"),
        ("live_game_blog", "0041_remove_stadiumconfig_lights"),
    ]

    operations = [
        migrations.AddField(
            model_name="pickemregisterannual",
            name="favorite_team",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="pickem_favorite_registrations",
                to="live_game_blog.team",
            ),
        ),
    ]
