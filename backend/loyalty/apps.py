from django.apps import AppConfig


class LoyaltyConfig(AppConfig):
    """Coffee Club cards and their stamps."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "loyalty"
    verbose_name = "Coffee Club"
