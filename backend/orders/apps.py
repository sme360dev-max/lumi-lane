from django.apps import AppConfig


class OrdersConfig(AppConfig):
    """Pickup orders placed from the website's shopping bag."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "orders"
    verbose_name = "Orders"
