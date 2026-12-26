from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("live_game_blog", "0043_alter_blogentry_blog_time_alter_game_neutral_site_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="team",
            name="abbreviation",
            field=models.CharField(blank=True, max_length=5, null=True),
        ),
    ]
