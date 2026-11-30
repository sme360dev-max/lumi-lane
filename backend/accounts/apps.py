from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """Guests' website accounts (Login / Sign Up on the website)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Customers"
