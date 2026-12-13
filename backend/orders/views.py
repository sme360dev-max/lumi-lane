"""POST /api/orders/: a pickup order from the website's shopping bag, priced from the menu on the server."""

import json
import logging
from datetime import datetime, timedelta
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone

from accounts.api import api_view, client_ip, error, read_json, text, too_many
from accounts.models import customer_from_request
from content.text import opening_week
from menu.models import MenuItem, MenuSection, PriceOption

from .models import Order, OrderLine

logger = logging.getLogger(__name__)

MAX_LINES = 30
MAX_QUANTITY = 20
LEAD_MINUTES = 20
MAX_DAYS_AHEAD = 14
# Pickup follows the opening hours in Website content; the last one is 15 minutes before close.
LAST_PICKUP_BEFORE_CLOSE = timedelta(minutes=15)


def resolve_line(key):
    """(menu item, name, option, price in cents) for a bag line key, or None if it cannot be sold now.

    Keys come from the website: JSON ["item-slug", "standard" | "glass" | "bottle" | "[group, size]"].
    The price is always the menu's current price, never one sent by the browser.
    """
    try:
        slug, option = json.loads(key)
        if not isinstance(slug, str) or not isinstance(option, str):
            return None
    except (ValueError, TypeError):
        return None
    item = (
        MenuItem.objects.select_related("section__category")
        .filter(slug=slug, is_available=True, section__is_active=True, section__category__is_active=True)
        .first()
    )
    if item is None:
        return None
    kind = item.section.kind
    if kind == MenuSection.Kind.STANDARD and option == "standard" and item.price:
        return item, item.name, "", int(round(item.price * 100))
    if kind == MenuSection.Kind.WINE and option in ("glass", "bottle"):
        price = item.glass_price if option == "glass" else item.bottle_price
        return (item, item.name, option.title(), int(round(price * 100))) if price else None
    if kind == MenuSection.Kind.ACAI:
        try:
            group, label = json.loads(option)
        except (ValueError, TypeError):
            return None
        row = PriceOption.objects.filter(
            section__category=item.section.category, section__kind=MenuSection.Kind.PRICING,
            section__is_active=True, group=group, label=label,
        ).first()
        return (item, item.name, f"{group} · {label}", int(round(row.price * 100))) if row else None
    return None


def check_pickup(value):
    """The pickup time as an aware datetime, or an error message."""
    try:
        naive = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None, "Choose a pickup time."
    if naive.tzinfo is not None:
        naive = timezone.localtime(naive).replace(tzinfo=None)
    pickup = timezone.make_aware(naive.replace(second=0, microsecond=0))
    now = timezone.now()
    if pickup < now + timedelta(minutes=LEAD_MINUTES):
        return None, f"Choose a time at least {LEAD_MINUTES} minutes from now."
    if pickup > now + timedelta(days=MAX_DAYS_AHEAD):
        return None, f"Orders can be placed up to {MAX_DAYS_AHEAD} days ahead."
    hours = opening_week()[naive.weekday()]
    if hours is None:
        return None, "We are closed that day. Choose another one."
    opens, closes = hours
    last = (datetime.combine(naive.date(), closes) - LAST_PICKUP_BEFORE_CLOSE).time()
    if not opens <= naive.time() <= last:
        return None, f"Pickup is between {opens:%H:%M} and {last:%H:%M} that day."
    return pickup, None


def _send_order_notification(order_id):
    try:
        if not settings.BOOKING_NOTIFICATION_EMAIL:
            raise RuntimeError("BOOKING_NOTIFICATION_EMAIL is not configured")
        order = Order.objects.prefetch_related("lines").get(pk=order_id)
        local = timezone.localtime(order.pickup_at)
        lines = "\n".join(
            f"  {line.quantity} × {line.name}{f' ({line.variant})' if line.variant else ''}  ${line.line_cents / 100:.2f}"
            for line in order.lines.all()
        )
        base = settings.PUBLIC_BACKEND_URL.rstrip("/")
        body = (
            f"New pickup order {order.number}\n\n"
            f"Pickup: {local:%A %d %B, %H:%M}\n"
            f"Name: {order.name}\nPhone: {order.phone}\nEmail: {order.email}\n\n"
            f"{lines}\n\nTotal: {order.total} (pay at the counter)\n"
            + (f"\nNotes: {order.notes}\n" if order.notes else "")
            + (f"\nOpen in the admin: {base}/admin/orders/order/{order.pk}/change/\n" if base else "")
        )
        EmailMultiAlternatives(
            subject=f"New pickup order {order.number} · {order.name} · {local:%a %d %b, %H:%M} · {order.total}",
            body=body, from_email=settings.DEFAULT_FROM_EMAIL,
            to=[settings.BOOKING_NOTIFICATION_EMAIL], reply_to=[order.email],
        ).send(fail_silently=False)
        Order.objects.filter(pk=order_id).update(notification_status=Order.NotificationStatus.SENT)
    except Exception:
        logger.exception("Order notification failed for order id %s", order_id)
        Order.objects.filter(pk=order_id).update(notification_status=Order.NotificationStatus.FAILED)


@api_view({"POST"})
def order_create(request):
    payload = read_json(request)
    if payload is None:
        return error("The order could not be read.")
    try:
        request_id = UUID(str(payload.get("requestId")))
    except (ValueError, TypeError, AttributeError):
        return error("Invalid request id.")
    existing = Order.objects.filter(request_id=request_id).first()
    if existing:  # a retry of an order that already went through
        return JsonResponse({"order": existing.as_json()}, status=200)

    name, email, phone = text(payload, "name", 120), text(payload, "email", 254), text(payload, "phone", 40)
    notes = text(payload, "notes", 1000)
    errors = {}
    if not 1 <= len(name) <= 120:
        errors["name"] = "Please tell us your name."
    try:
        validate_email(email)
    except ValidationError:
        errors["email"] = "Enter a valid email address."
    if not 8 <= sum(ch.isdigit() for ch in phone) <= 15 or len(phone) > 40:
        errors["phone"] = "Enter a valid contact number."
    if len(notes) > 1000:
        errors["notes"] = "Notes can be up to 1,000 characters."
    pickup, pickup_error = check_pickup(payload.get("pickupAt"))
    if pickup_error:
        errors["pickupAt"] = pickup_error

    raw_lines = payload.get("lines")
    resolved = []
    unavailable = []
    if not isinstance(raw_lines, list) or not 1 <= len(raw_lines) <= MAX_LINES:
        errors["lines"] = "Your bag is empty."
    else:
        for raw in raw_lines:
            key = raw.get("key") if isinstance(raw, dict) else None
            quantity = raw.get("quantity") if isinstance(raw, dict) else None
            if not isinstance(key, str) or not isinstance(quantity, int) or not 1 <= quantity <= MAX_QUANTITY:
                errors["lines"] = f"Each item can be ordered 1 to {MAX_QUANTITY} times."
                break
            found = resolve_line(key)
            if found is None:
                unavailable.append(key)
            else:
                resolved.append((*found, quantity))
        if unavailable:
            errors["lines"] = "Some items are no longer available. Refresh the menu and check your bag."
    if errors:
        return error("Please check the highlighted details.", 400, errors | ({"unavailable": unavailable} if unavailable else {}))
    if too_many("orders", client_ip(request), 15, 3600):
        return error("Too many orders from this connection. Please call us instead.", 429)

    customer = customer_from_request(request)
    with transaction.atomic():
        order = Order.objects.create(
            request_id=request_id, customer=customer, name=name, email=email, phone=phone, pickup_at=pickup, notes=notes,
            total_cents=sum(price * qty for *_, price, qty in resolved),
        )
        OrderLine.objects.bulk_create(
            OrderLine(order=order, menu_item=item, name=item_name, variant=variant, unit_cents=price,
                      quantity=qty, line_cents=price * qty)
            for item, item_name, variant, price, qty in resolved
        )
        transaction.on_commit(lambda: _send_order_notification(order.pk))
    return JsonResponse({"order": order.as_json()}, status=201)
