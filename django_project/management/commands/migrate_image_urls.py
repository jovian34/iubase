import re

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import CharField, TextField


SOURCE_HOST = "iubase.com"
CDN_HOST = "adrastea.tor1.cdn.digitaloceanspaces.com"
SOURCE_URL = re.compile(r"(?i)(https?://)iubase\.com(?=/wp-content/uploads/)")


class Command(BaseCommand):
    help = "Replace iubase.com image URL hosts in stored text fields with the CDN host."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Write the replacements to the database (default is a dry run).",
        )

    def handle(self, *args, **options):
        changes = []
        for model in apps.get_models():
            primary_key = model._meta.pk
            for field in model._meta.concrete_fields:
                if field.primary_key or not isinstance(field, (CharField, TextField)):
                    continue

                queryset = model._base_manager.filter(
                    **{f"{field.name}__contains": SOURCE_HOST}
                ).only(primary_key.name, field.name)
                for obj in queryset.iterator(chunk_size=500):
                    value = getattr(obj, field.name)
                    if not isinstance(value, str):
                        continue
                    updated = SOURCE_URL.sub(
                        lambda match: f"{match.group(1)}{CDN_HOST}", value
                    )
                    if updated != value:
                        changes.append(
                            (model, primary_key.name, obj.pk, field.name, updated)
                        )

        if not changes:
            self.stdout.write("No matching image URLs found.")
            return

        action = "Would update" if not options["apply"] else "Updated"
        self.stdout.write(f"{action} {len(changes)} field value(s):")
        for model, pk_name, pk, field_name, _ in changes:
            self.stdout.write(f"  {model._meta.label} {pk_name}={pk}: {field_name}")

        if options["apply"]:
            with transaction.atomic():
                for model, pk_name, pk, field_name, value in changes:
                    model._base_manager.filter(**{pk_name: pk}).update(
                        **{field_name: value}
                    )
            self.stdout.write(self.style.SUCCESS("Database updates committed."))
        else:
            self.stdout.write("Dry run only. Re-run with --apply to save these changes.")
