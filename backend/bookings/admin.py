from django.contrib import admin, messages
from django.db.models import Count, Q
from django.http import HttpResponseRedirect
from django.utils import timezone
from django.utils.formats import date_format, time_format
from django.utils.html import format_html

from admin_ui.quick_status import QuickStatusMixin
from admin_ui.tabs import QuickTabsMixin

from .models import BookingRequest
from .views import _send_booking_notification

STATUS_CHIPS = {
    "new": "hv-chip-pending",
    "contacted": "hv-chip-approved",
    "confirmed": "hv-chip-approved",
    "cancelled": "hv-chip-rejected",
}
# The email that tells the venue about a request: only worth a colour when it failed.
EMAIL_CHIPS = {
    "pending": ("hv-chip-muted", "Sending"),
    "sent": ("hv-chip-muted", "Sent"),
    "failed": ("hv-chip-rejected", "Not sent"),
}


class ShowFilter(admin.SimpleListFilter):
    """The quick tabs above the list: what needs doing, today, coming up, done."""

    title = "show"
    parameter_name = "show"
    hidden_in_bar = True  # drawn as tabs, not as a dropdown (admin/filter.html)

    CHOICES = (
        ("reply", "Needs a reply"),
        ("today", "Today"),
        ("upcoming", "Coming up"),
        ("past", "Past"),
    )

    def lookups(self, request, model_admin):
        return self.CHOICES

    @staticmethod
    def conditions():
        today = timezone.localdate()
        active = ~Q(status=BookingRequest.Status.CANCELLED)
        return {
            "reply": Q(status=BookingRequest.Status.NEW),
            "today": Q(date=today) & active,
            "upcoming": Q(date__gte=today) & active,
            "past": Q(date__lt=today),
        }

    def queryset(self, request, queryset):
        condition = self.conditions().get(self.value())
        return queryset.filter(condition) if condition is not None else queryset


class EmailFilter(admin.ChoicesFieldListFilter):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.title = "email to the venue"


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
class BookingRequestAdmin(QuickStatusMixin, QuickTabsMixin, admin.ModelAdmin):
    list_intro = (
        "Table requests from the website and bookings taken by phone. "
        "Press Confirm once the table is set, or open a request to call the guest, change it or cancel it."
    )
    list_empty_text = "New requests from the website will show up here."
    actions = (mark_confirmed, mark_contacted, mark_cancelled, resend_failed_notifications)
    add_label = "Add a phone booking"
    list_display = ("guest_summary", "visit_summary", "party_size", "status_badge", "next_step", "email_badge")
    list_display_links = ("guest_summary",)
    list_filter = (ShowFilter, "status", ("notification_status", EmailFilter))
    search_fields = ("name", "email", "phone")
    search_placeholder = "Search by guest name, email or phone"
    ordering = ("-submitted_at",)
    list_per_page = 30
    readonly_fields = ("request_id", "submitted_at", "venue_email")
    quick_tab_param = "show"
    quick_tab_all_label = "All"
    quick_steps = {
        BookingRequest.Status.NEW: (BookingRequest.Status.CONFIRMED, "Confirm", "is-go"),
        BookingRequest.Status.CONTACTED: (BookingRequest.Status.CONFIRMED, "Confirm", "is-go"),
    }
    fieldsets = (
        ("Reservation", {"fields": (("date", "time"), "guests", "status", "notes")}),
        ("Guest details", {"fields": ("name", "email", "phone")}),
        ("Received", {"fields": ("submitted_at", "venue_email")}),
    )

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            # A phone booking: just the reservation and the guest.
            return (
                ("Reservation", {"fields": (("date", "time"), "guests", "notes")}),
                ("Guest details", {"fields": ("name", "email", "phone")}),
            )
        # The status is changed with the buttons at the top, not a dropdown as well.
        reservation = ("Reservation", {"fields": (("date", "time"), "guests", "notes")})
        received = ["submitted_at", "venue_email"]
        if request.user.is_superuser:
            received.append("request_id")  # only for tracing a request with support
        return (reservation, self.fieldsets[1], ("Received", {"fields": received}))

    def get_quick_tabs(self, request):
        conditions = ShowFilter.conditions()
        counts = BookingRequest.objects.aggregate(**{key: Count("pk", filter=q) for key, q in conditions.items()})
        # The past only grows; a count there is noise.
        return [(key, label, None if key == "past" else counts[key]) for key, label in ShowFilter.CHOICES]

    def get_ordering(self, request):
        show = request.GET.get("show")
        if show in ("today", "upcoming"):
            return ("date", "time")  # soonest first
        if show == "past":
            return ("-date", "-time")
        return super().get_ordering(request)

    def quick_status_message(self, obj):
        return f"{obj.name}: booking confirmed for {date_format(obj.date, 'l j F')}, {time_format(obj.time, 'g:i A')}."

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

    @admin.display(description="Email to venue", ordering="notification_status")
    def email_badge(self, obj):
        css, label = EMAIL_CHIPS[obj.notification_status]
        return format_html('<span class="hv-chip {}">{}</span>', css, label)

    @admin.display(description="Email to the venue")
    def venue_email(self, obj):
        return {
            "pending": "Sending…",
            "sent": "Sent",
            "failed": "Not sent. Tick it on the list and choose “Retry failed email notifications”.",
        }[obj.notification_status]

    @admin.display(description="Next step")
    def next_step(self, obj):
        return super().next_step(obj)
