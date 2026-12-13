from django.apps import AppConfig
from django.db.models.signals import post_migrate


class ContentConfig(AppConfig):
    """Website wording, news posts and the loyalty programme, edited from the admin."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "content"
    verbose_name = "Website"

    def ready(self):
        post_migrate.connect(sync_defaults, sender=self, dispatch_uid="content.sync_defaults")


def sync_defaults(**kwargs):
    """Give every line of content/pages.py its row in the database.

    Edited rows keep their text. A row nobody has edited follows the code's new original text,
    and rows whose key the website no longer uses are removed, so the admin stays in step with it.
    """
    from .models import LoyaltyProgram, SiteText
    from .pages import PAGES, page_fields
    from .text import encode

    existing = {row.key: row for row in SiteText.objects.all()}
    lines = [(page["id"], field) for page in PAGES for field in page_fields(page)]
    for order, (page_id, field) in enumerate(lines):
        default = encode(field, field["default"])
        values = {
            "page": page_id, "label": field["label"], "default_value": default,
            "multiline": field["kind"] == "long", "help_text": "", "order": order,
        }
        row = existing.get(field["key"])
        if row is None:
            SiteText.objects.create(key=field["key"], value=default, **values)
        else:
            if row.value == row.default_value and row.default_value != default:
                values["value"] = default  # unedited: take the new wording
            if any(getattr(row, name) != value for name, value in values.items()):
                SiteText.objects.filter(pk=row.pk).update(**values)
    SiteText.objects.exclude(key__in=[field["key"] for _, field in lines]).delete()
    LoyaltyProgram.load()
