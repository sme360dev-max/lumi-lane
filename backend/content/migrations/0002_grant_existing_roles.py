"""Give the existing Manager and Menu editor roles the new Website area.

Preset roles are only created on an empty database (staff/roles.py), so a venue that already
has them would otherwise need someone to tick the new boxes by hand.
"""

from django.contrib.auth.management import create_permissions
from django.db import migrations

MODELS = ("sitetext", "newspost", "loyaltyprogram", "loyaltymilestone")
GRANTS = {
    "Manager": ("view", "add", "change", "delete"),
    "Menu editor": ("view", "add", "change", "delete"),
    "Front of house": ("view",),
    "View only": ("view",),
}


def grant(apps, schema_editor):
    config = apps.get_app_config("content")
    config.models_module = True
    create_permissions(config, apps=apps, verbosity=0)
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    for name, actions in GRANTS.items():
        group = Group.objects.filter(name=name).first()
        if group is None:
            continue
        codenames = [f"{action}_{model}" for model in MODELS for action in actions]
        group.permissions.add(*Permission.objects.filter(content_type__app_label="content", codename__in=codenames))


class Migration(migrations.Migration):
    dependencies = [
        ("content", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(grant, migrations.RunPython.noop)]
