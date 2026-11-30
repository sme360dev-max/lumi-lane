from django.contrib import admin, messages
from django.db.models import Count
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html, format_html_join

from admin_ui.tabs import QuickTabsMixin

from .models import Order, OrderLine

STATUS_CHIPS = {
    Order.Status.NEW: "hv-chip-pending",
    Order.Status.PREPARING: "hv-chip-pending",
    Order.Status.READY: "hv-chip-approved",
    Order.Status.COLLECTED: "hv-chip-muted",
    Order.Status.CANCELLED: "hv-chip-rejected",
}
# (status, button label, css class) for the row of buttons on an open order.
STATUS_BUTTONS = (
    (Order.Status.PREPARING, "Start preparing", ""),
    (Order.Status.READY, "Ready for pickup", "is-go"),
    (Order.Status.COLLECTED, "Collected", ""),
    (Order.Status.CANCELLED, "Cancel order", "is-stop"),
)


def _status_action(status, description):
    @admin.action(description=description, permissions=("change",))
    def action(modeladmin, request, queryset):
        count = queryset.exclude(status=status).update(status=status, updated_at=timezone.now())
        modeladmin.message_user(request, f"Marked {count} order{'s' if count != 1 else ''} as {Order.Status(status).label.lower()}.")

    action.__name__ = f"mark_{status}"
    return action


@admin.register(Order)
class OrderAdmin(QuickTabsMixin, admin.ModelAdmin):
    list_title = "Pickup orders"
    list_display = ("order_card", "pickup", "items", "total_cell", "status_chip", "email_chip")
    list_display_links = ("order_card",)
    search_fields = ("name", "email", "phone", "lines__name")
    date_hierarchy = "pickup_at"
    ordering = ("pickup_at",)
    list_per_page = 50
    quick_tab_param = "status__exact"
    actions = (
        _status_action(Order.Status.PREPARING, "Mark selected as preparing"),
        _status_action(Order.Status.READY, "Mark selected as ready for pickup"),
        _status_action(Order.Status.COLLECTED, "Mark selected as collected"),
        _status_action(Order.Status.CANCELLED, "Mark selected as cancelled"),
    )
    readonly_fields = ("items_table", "total_cell", "payment", "customer", "created_at", "notification_status")
    fieldsets = (
        ("Pickup", {"fields": ("items_table", "pickup_at", "status", "notes")}),
        ("Guest", {"fields": ("name", "email", "phone", "customer")}),
        ("Payment", {"fields": ("total_cell", "payment", "created_at", "notification_status")}),
    )
    change_form_template = "admin/orders/order/change_form.html"

    def has_add_permission(self, request):
        return False  # orders come from the website

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_items=Count("lines"))

    def get_quick_tabs(self, request):
        counts = dict(Order.objects.values_list("status").annotate(n=Count("id")))
        return [(value, label, counts.get(value, 0)) for value, label in Order.Status.choices]

    def save_model(self, request, obj, form, change):
        status = request.POST.get("_status")
        if change and status in Order.Status.values:
            obj.status = status
        super().save_model(request, obj, form, change)

    def response_change(self, request, obj):
        if request.POST.get("_status") in Order.Status.values:
            self.message_user(request, f"Order {obj.number}: {obj.get_status_display().lower()}.", messages.SUCCESS)
            return HttpResponseRedirect(request.get_full_path())
        return super().response_change(request, obj)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, object_id)
        extra = {
            "status_buttons": [(str(v), label, css) for v, label, css in STATUS_BUTTONS],
            "status_chip": STATUS_CHIPS.get(obj.status, "") if obj else "",
            "show_save_and_add_another": False,
        }
        return super().change_view(request, object_id, form_url, {**(extra_context or {}), **extra})

    @admin.display(description="Order", ordering="-created_at")
    def order_card(self, obj):
        return format_html('<span class="hv-record-primary">{} · {}</span><span class="hv-record-secondary">{}</span>',
                           obj.number, obj.name, obj.phone)

    @admin.display(description="Pickup", ordering="pickup_at")
    def pickup(self, obj):
        local = timezone.localtime(obj.pickup_at)
        return format_html('<span class="hv-record-primary">{}</span><span class="hv-record-secondary">{}</span>',
                           date_format(local, "l j F"), date_format(local, "g:i A"))

    @admin.display(description="Items", ordering="_items")
    def items(self, obj):
        return obj._items

    @admin.display(description="Items ordered")
    def items_table(self, obj):
        rows = format_html_join(
            "", "<tr><td>{} ×</td><td>{}<span class=\"hv-record-secondary\">{}</span></td><td>${}</td></tr>",
            ((line.quantity, line.name, line.variant, f"{line.line_cents / 100:.2f}") for line in obj.lines.all()),
        )
        return format_html('<table class="hv-order-lines"><tbody>{}</tbody><tfoot><tr><td></td><td>Total</td>'
                           '<td>{}</td></tr></tfoot></table>', rows, obj.total)

    @admin.display(description="Total", ordering="total_cents")
    def total_cell(self, obj):
        return obj.total

    @admin.display(description="Status", ordering="status")
    def status_chip(self, obj):
        return format_html('<span class="hv-chip {}">{}</span>', STATUS_CHIPS[obj.status], obj.get_status_display())

    @admin.display(description="Email", ordering="notification_status")
    def email_chip(self, obj):
        css = {"sent": "hv-chip-approved", "failed": "hv-chip-rejected"}.get(obj.notification_status, "hv-chip-pending")
        return format_html('<span class="hv-chip {}">{}</span>', css, obj.get_notification_status_display())
