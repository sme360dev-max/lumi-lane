r"""
   \==================================================================
   \==   @ Henvo                                                    ==
   \==   @ author: Mai Quoc Viet                                    ==
   \==   @ project: knowledge                                       ==
   \==   @ copyright: (c) 2026 Henvo. All rights reserved.          ==
   \==================================================================
"""

from django import template
from django.utils import timezone
from django.utils.html import format_html
from django.templatetags.static import static

from admin_ui.nav import build_nav
from admin_ui.text_format import group_digits

register = template.Library()

ICON_SPRITE = "admin_ui/img/admin-icons.svg"

@register.simple_tag(takes_context=True)
def admin_nav(context):
    """The sidebar sections for the signed-in staff member, or none."""
    request = context.get("request")
    if request is None or not getattr(request.user, "is_staff", False):
        return []
    return build_nav(request)


@register.simple_tag
def icon(name, extra=""):
    """
    One glyph from the admin's own icon sprite.

    A sprite rather than an icon font: every glyph is drawn in the same 24-unit
    grid with the same stroke, takes its colour from the text around it, and
    nothing is fetched from a third party.
    """
    classes = f"hv-i {extra}".strip()
    return format_html(
        '<svg class="{}" aria-hidden="true" focusable="false"><use href="{}#{}"></use></svg>',
        classes,
        static(ICON_SPRITE),
        name,
    )


@register.filter
def initials(user):
    """Two letters for the avatar circle: first and last name, else the username."""
    first = (getattr(user, "first_name", "") or "").strip()
    last = (getattr(user, "last_name", "") or "").strip()
    if first or last:
        letters = (last[:1] + first[:1]) if last and first else (first or last)[:2]
    else:
        letters = (getattr(user, "username", "") or "?")[:2]
    return letters.upper()


@register.filter
def digits(value):
    """450000 as 450,000, for numbers set in running text."""
    return group_digits(value)


@register.simple_tag
def today_label():
    """Today at the venue (Adelaide), e.g. "Sunday 22 November 2026"."""
    today = timezone.localdate()
    return f"{today:%A} {today.day} {today:%B %Y}"


@register.simple_tag
def greeting():
    """A greeting based on the venue's local time (Adelaide)."""
    hour = timezone.localtime().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


@register.simple_tag
def booking_dashboard_counts():
    """A few useful totals and the next reservations, without loading the full lists."""
    try:
        from bookings.models import BookingRequest
        from menu.models import MenuItem

        today = timezone.localdate()
        active = BookingRequest.objects.exclude(status=BookingRequest.Status.CANCELLED)
        return {
            "new": BookingRequest.objects.filter(status=BookingRequest.Status.NEW).count(),
            "today": active.filter(date=today).count(),
            "email_issues": BookingRequest.objects.filter(
                notification_status=BookingRequest.NotificationStatus.FAILED
            ).count(),
            "sold_out": MenuItem.objects.filter(is_available=False).count(),
            "new_orders": _new_orders(),
            "upcoming": list(active.filter(date__gte=today).order_by("date", "time")[:6]),
        }
    except Exception:
        return {"new": 0, "today": 0, "email_issues": 0, "sold_out": 0, "new_orders": 0, "upcoming": []}


def _new_orders():
    from orders.models import Order

    return Order.objects.filter(status=Order.Status.NEW).count()


@register.simple_tag
def website_dashboard():
    """Website content at a glance: live news, edited wording and the loyalty card."""
    try:
        from django.db.models import F

        from content.models import LoyaltyProgram, NewsPost, SiteText

        now = timezone.now()
        live = NewsPost.objects.filter(is_published=True, published_at__lte=now)
        latest = live.defer("cover").order_by("-published_at").first()
        program = LoyaltyProgram.load()
        return {
            "news_live": live.count(),
            "news_scheduled": NewsPost.objects.filter(is_published=True, published_at__gt=now).count(),
            "latest": latest,
            "texts_edited": SiteText.objects.exclude(value=F("default_value")).count(),
            "texts_total": SiteText.objects.count(),
            "loyalty": program,
        }
    except Exception:
        return {}
