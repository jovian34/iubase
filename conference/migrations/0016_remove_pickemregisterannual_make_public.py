from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("conference", "0015_pickemregisterannual_thumbnail"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="pickemregisterannual",
            name="make_public",
        ),
    ]
