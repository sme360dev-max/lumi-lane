"""Give the existing roles the new Orders and Coffee Club areas (preset roles are only created on an empty database)."""

from django.contrib.auth.management import create_permissions
from django.db import migrations

ALL = ("view", "add", "change", "delete")
GRANTS = {
    "Manager": {("orders", "order"): ("view", "change", "delete"), ("loyalty", "clubmember"): ALL,
                ("accounts", "customer"): ("view", "change")},
    "Front of house": {("orders", "order"): ("view", "change"), ("loyalty", "clubmember"): ("view", "add", "change"),
                       ("accounts", "customer"): ("view",)},
    "View only": {("orders", "order"): ("view",), ("loyalty", "clubmember"): ("view",)},
}


def grant(apps, schema_editor):
    for label in ("orders", "loyalty", "accounts"):
        config = apps.get_app_config(label)
        config.models_module = True
        create_permissions(config, apps=apps, verbosity=0)
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    for name, grants in GRANTS.items():
        group = Group.objects.filter(name=name).first()
        if group is None:
            continue
        for (app, model), actions in grants.items():
            group.permissions.add(*Permission.objects.filter(
                content_type__app_label=app, codename__in=[f"{action}_{model}" for action in actions]
            ))


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0001_initial"),
        ("loyalty", "0002_alter_clubmember_options_clubmember_customer_and_more"),
        ("accounts", "0001_initial"),
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
    ]

    operations = [migrations.RunPython(grant, migrations.RunPython.noop)]
