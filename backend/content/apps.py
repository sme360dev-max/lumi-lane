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
    """Add any page text defined in content/defaults.py that the database does not have yet.

    Edited rows keep their text. A row nobody has edited follows the code's new original text,
    and rows whose key the website no longer uses are removed, so the admin stays in step with it.
    """
    from .defaults import HELP, TEXTS
    from .models import LoyaltyProgram, SiteText

    existing = {row.key: row for row in SiteText.objects.all()}
    for order, (page, key, label, default, multiline) in enumerate(TEXTS):
        fields = {
            "page": page, "label": label, "default_value": default, "multiline": multiline,
            "help_text": HELP.get(key, ""), "order": order,
        }
        row = existing.get(key)
        if row is None:
            SiteText.objects.create(key=key, value=default, **fields)
        else:
            if row.value == row.default_value and row.default_value != default:
                fields["value"] = default  # unedited: take the new wording
            if any(getattr(row, name) != value for name, value in fields.items()):
                SiteText.objects.filter(pk=row.pk).update(**fields)
    SiteText.objects.exclude(key__in=[key for _, key, *_ in TEXTS]).delete()
    LoyaltyProgram.load()
