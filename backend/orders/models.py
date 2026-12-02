import uuid

from django.db import models


class Order(models.Model):
    """A pickup order placed from the website's shopping bag. Paid at the counter on collection."""

    class Status(models.TextChoices):
        NEW = "new", "New"
        PREPARING = "preparing", "Preparing"
        READY = "ready", "Ready for pickup"
        COLLECTED = "collected", "Collected"
        CANCELLED = "cancelled", "Cancelled"

    class Payment(models.TextChoices):
        IN_STORE = "in_store", "Pay at the counter"
        PAID = "paid", "Paid"

    class NotificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    customer = models.ForeignKey(
        "accounts.Customer", verbose_name="Website account", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="orders",
    )
    name = models.CharField("Name", max_length=120)
    email = models.EmailField("Email", max_length=254)
    phone = models.CharField("Phone", max_length=40)
    pickup_at = models.DateTimeField("Pickup time", db_index=True)
    notes = models.TextField("Notes", blank=True)
    status = models.CharField("Status", max_length=12, choices=Status.choices, default=Status.NEW, db_index=True)
    payment = models.CharField("Payment", max_length=10, choices=Payment.choices, default=Payment.IN_STORE)
    total_cents = models.PositiveIntegerField("Total (cents)", default=0)
    notification_status = models.CharField(
        "Email notification", max_length=10, choices=NotificationStatus.choices, default=NotificationStatus.PENDING
    )
    kitchen_printed_at = models.DateTimeField(
        "Kitchen ticket printed", null=True, blank=True,
        help_text="Set the first time the 80 mm kitchen ticket prints, so the kitchen screen prints each order once.",
    )
    created_at = models.DateTimeField("Placed", auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField("Updated", auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Pickup order"
        verbose_name_plural = "Pickup orders"

    def __str__(self):
        return f"{self.number} · {self.name}"

    @property
    def number(self):
        return f"#{1000 + self.pk}" if self.pk else "#—"

    @property
    def total(self):
        return f"${self.total_cents / 100:.2f}"

    def as_json(self):
        from django.utils import timezone
        from django.utils.formats import date_format

        local = timezone.localtime(self.pickup_at)
        return {
            "number": self.number,
            "status": self.status,
            "statusLabel": self.get_status_display(),
            "pickupAt": self.pickup_at.isoformat(),
            "pickupLabel": f"{date_format(local, 'l j F')}, {date_format(local, 'g:i A')}",
            "totalCents": self.total_cents,
            "lines": [
                {"name": line.name, "variant": line.variant, "quantity": line.quantity, "lineCents": line.line_cents}
                for line in self.lines.all()
            ],
        }


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    menu_item = models.ForeignKey(
        "menu.MenuItem", verbose_name="Menu item", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    name = models.CharField("Item", max_length=120)
    variant = models.CharField("Option", max_length=120, blank=True)
    unit_cents = models.PositiveIntegerField("Price each (cents)")
    quantity = models.PositiveSmallIntegerField("Qty")
    line_cents = models.PositiveIntegerField("Line total (cents)")

    class Meta:
        ordering = ("id",)
        verbose_name = "Item"
        verbose_name_plural = "Items"

    def __str__(self):
        return f"{self.quantity} × {self.name}"
