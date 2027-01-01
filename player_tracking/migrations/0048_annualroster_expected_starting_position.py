from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("player_tracking", "0047_alter_transaction_trans_event"),
    ]

    operations = [
        migrations.AddField(
            model_name="annualroster",
            name="expected_starting_position",
            field=models.CharField(
                blank=True,
                choices=[
                    ("SP Friday", "SP Friday"),
                    ("SP Saturday", "SP Saturday"),
                    ("SP Sunday", "SP Sunday"),
                    ("SP Midweek", "SP Midweek"),
                    ("Closer", "Closer"),
                    ("C", "C"),
                    ("1B", "1B"),
                    ("2B", "2B"),
                    ("SS", "SS"),
                    ("3B", "3B"),
                    ("LF", "LF"),
                    ("CF", "CF"),
                    ("RF", "RF"),
                    ("DH", "DH"),
                ],
                max_length=20,
                null=True,
            ),
        ),
        migrations.AddConstraint(
            model_name="annualroster",
            constraint=models.UniqueConstraint(
                condition=models.Q(expected_starting_position__isnull=False),
                fields=("spring_year", "expected_starting_position"),
                name="unique_expected_starter_per_spring_position",
            ),
        ),
    ]
