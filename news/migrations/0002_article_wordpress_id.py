from django.db import migrations, models


def add_wordpress_id_column_if_missing(apps, schema_editor):
    table_name = "news_article"
    column_name = "wordpress_id"
    with schema_editor.connection.cursor() as cursor:
        existing_columns = {
            column.name
            for column in schema_editor.connection.introspection.get_table_description(
                cursor, table_name
            )
        }
    if column_name in existing_columns:
        return

    Article = apps.get_model("news", "Article")
    field = models.PositiveBigIntegerField(blank=True, null=True, unique=True)
    field.set_attributes_from_name(column_name)
    with schema_editor.connection.schema_editor() as nested_editor:
        nested_editor.add_field(Article, field)


class Migration(migrations.Migration):
    dependencies = [
        ("news", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[migrations.RunPython(add_wordpress_id_column_if_missing)],
            state_operations=[
                migrations.AddField(
                    model_name="article",
                    name="wordpress_id",
                    field=models.PositiveBigIntegerField(
                        blank=True, null=True, unique=True
                    ),
                ),
            ],
        ),
    ]
