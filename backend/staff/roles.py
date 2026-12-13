"""
Ready-made roles (Django groups) for a café team.

They are created after `migrate` when missing, so a fresh database starts with them.
A role that already exists is never touched: changes made in the admin are kept.
"""

from django.contrib.auth.models import Group

from .permissions import managed_permissions, split

ALL = ("view", "add", "change", "delete")
MENU = ("menuitem", "menusection", "priceoption", "menucategory")
WEBSITE = ("sitetext", "newspost", "loyaltyprogram", "loyaltymilestone")
# Counter work: orders, stamping Coffee Club cards and looking up customers.
COUNTER = {
    ("orders", "order"): ("view", "change"),
    ("loyalty", "clubmember"): ("view", "add", "change"),
    ("accounts", "customer"): ("view",),
}

# name -> (description, {(app, model): actions})
ROLES = {
    "Manager": (
        "Runs the venue: bookings, the menu, website content and staff accounts. Cannot delete accounts or change roles.",
        {
            ("bookings", "bookingrequest"): ALL,
            **{("menu", m): ALL for m in MENU},
            **{("content", m): ALL for m in WEBSITE},
            ("orders", "order"): ("view", "change", "delete"),
            ("loyalty", "clubmember"): ALL,
            ("accounts", "customer"): ("view", "change"),
            ("auth", "user"): ("view", "add", "change"),
            ("auth", "group"): ("view",),
        },
    ),
    "Front of house": (
        "Handles table requests and pickup orders, stamps Coffee Club cards, and can look up the menu.",
        {
            ("bookings", "bookingrequest"): ("view", "add", "change"),
            ("menu", "menuitem"): ("view",),
            **{("content", m): ("view",) for m in WEBSITE},
            **COUNTER,
        },
    ),
    "Menu editor": (
        "Keeps the menu and website current: prices, sold-out items, words and photos, news and rewards. Can see bookings.",
        {
            ("bookings", "bookingrequest"): ("view",),
            **{("menu", m): ALL for m in MENU},
            **{("content", m): ALL for m in WEBSITE},
        },
    ),
    "View only": (
        "Can look at bookings and the menu without changing anything.",
        {
            ("bookings", "bookingrequest"): ("view",),
            **{("menu", m): ("view",) for m in MENU},
            **{("content", m): ("view",) for m in WEBSITE},
        },
    ),
}


def describe(group_name):
    role = ROLES.get(group_name)
    return role[0] if role else ""


def create_default_roles(**kwargs):
    """post_migrate: add any preset role that does not exist yet."""
    permissions = list(managed_permissions())
    for name, (_, grants) in ROLES.items():
        group, created = Group.objects.get_or_create(name=name)
        if not created:
            continue
        group.permissions.set(
            p for p in permissions if split(p)[2] in grants.get(split(p)[:2], ())
        )
