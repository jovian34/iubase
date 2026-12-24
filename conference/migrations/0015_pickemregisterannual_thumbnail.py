from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("conference", "0014_pickemregisterannual_favorite_team"),
    ]

    operations = [
        migrations.AddField(
            model_name="pickemregisterannual",
            name="thumbnail",
            field=models.ImageField(
                blank=True,
                null=True,
                upload_to="pickem/thumbnails/",
            ),
        ),
    ]
