from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("conference", "0016_remove_pickemregisterannual_make_public"),
    ]

    operations = [
        migrations.AlterField(
            model_name="pickemregisterannual",
            name="display_name",
            field=models.CharField(max_length=40),
        ),
    ]
