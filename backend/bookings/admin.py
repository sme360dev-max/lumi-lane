from django.contrib import admin, messages
from django.http import HttpResponseRedirect
from django.utils.formats import date_format, time_format
from django.utils.html import format_html

from .models import BookingRequest
from .views import _send_booking_notification

STATUS_CHIPS = {
    "new": "hv-chip-pending",
    "contacted": "hv-chip-approved",
    "confirmed": "hv-chip-approved",
    "cancelled": "hv-chip-rejected",
}
EMAIL_CHIPS = {"pending": "hv-chip-pending", "sent": "hv-chip-approved", "failed": "hv-chip-rejected"}


@admin.action(description="Retry failed email notifications")
def resend_failed_notifications(modeladmin, request, queryset):
    failed = list(queryset.filter(notification_status=BookingRequest.NotificationStatus.FAILED).values_list("pk", flat=True))
    for booking_id in failed:
        _send_booking_notification(booking_id)
    sent = BookingRequest.objects.filter(pk__in=failed, notification_status=BookingRequest.NotificationStatus.SENT).count()
    if not failed:
        modeladmin.message_user(request, "None of the selected requests had a failed email.", messages.INFO)
    else:
        level = messages.SUCCESS if sent == len(failed) else messages.WARNING
        modeladmin.message_user(request, f"Resent {sent} of {len(failed)} failed notifications.", level)


def _status_action(status, description):
    @admin.action(description=description, permissions=("change",))
    def action(modeladmin, request, queryset):
        count = queryset.exclude(status=status).update(status=status)
        label = BookingRequest.Status(status).label.lower()
        modeladmin.message_user(request, f"Marked {count} request{'s' if count != 1 else ''} as {label}.", messages.SUCCESS)

    action.__name__ = f"mark_{status}"
    return action


mark_contacted = _status_action(BookingRequest.Status.CONTACTED, "Mark selected as contacted")
mark_confirmed = _status_action(BookingRequest.Status.CONFIRMED, "Mark selected as confirmed")
mark_cancelled = _status_action(BookingRequest.Status.CANCELLED, "Mark selected as cancelled")

# (status, button label, css class) for the row of buttons on an open request.
STATUS_BUTTONS = (
    (BookingRequest.Status.CONTACTED, "Contacted guest", ""),
    (BookingRequest.Status.CONFIRMED, "Confirm", "is-go"),
    (BookingRequest.Status.CANCELLED, "Cancel booking", "is-stop"),
    (BookingRequest.Status.NEW, "Back to new", ""),
)


@admin.register(BookingRequest)
class BookingRequestAdmin(admin.ModelAdmin):
    actions = (mark_confirmed, mark_contacted, mark_cancelled, resend_failed_notifications)
    add_label = "Add a phone booking"
    list_display = ("guest_summary", "visit_summary", "party_size", "status_badge", "email_badge")
    list_display_links = ("guest_summary",)
    list_filter = ("status", "notification_status", "date")
    search_fields = ("name", "email", "phone")
    date_hierarchy = "date"
    ordering = ("-submitted_at",)
    list_per_page = 30
    readonly_fields = ("request_id", "submitted_at", "notification_status")
    fieldsets = (
        ("Reservation", {"fields": (("date", "time"), "guests", "status", "notes")}),
        ("Guest details", {"fields": ("name", "email", "phone")}),
        ("Request tracking", {"fields": ("request_id", "notification_status", "submitted_at")}),
    )

    def save_model(self, request, obj, form, change):
        status = request.POST.get("_status")
        if change and status in BookingRequest.Status.values:
            obj.status = status
        super().save_model(request, obj, form, change)

    def response_change(self, request, obj):
        if request.POST.get("_status") in BookingRequest.Status.values:
            self.message_user(request, f"{obj.name}: reservation marked as {obj.get_status_display().lower()}.", messages.SUCCESS)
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

    @admin.display(description="Guest", ordering="name")
    def guest_summary(self, obj):
        return format_html('<span class="hv-record-primary">{}</span><span class="hv-record-secondary">{}</span>', obj.name, obj.email)

    @admin.display(description="Visit", ordering="date")
    def visit_summary(self, obj):
        return format_html(
            '<span class="hv-record-primary">{}</span><span class="hv-record-secondary">{}</span>',
            date_format(obj.date, "l j F Y"), time_format(obj.time, "g:i A"),
        )

    @admin.display(description="Party", ordering="guests")
    def party_size(self, obj):
        return format_html(
            '<span class="hv-party-size">{} <span>{}</span></span>', obj.guests, "guest" if obj.guests == 1 else "guests"
        )

    @admin.display(description="Reservation", ordering="status")
    def status_badge(self, obj):
        return format_html('<span class="hv-chip {}">{}</span>', STATUS_CHIPS[obj.status], obj.get_status_display())

    @admin.display(description="Email", ordering="notification_status")
    def email_badge(self, obj):
        return format_html(
            '<span class="hv-chip {}">{}</span>', EMAIL_CHIPS[obj.notification_status], obj.get_notification_status_display()
        )
