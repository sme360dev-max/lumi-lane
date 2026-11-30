from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse

from accounts.api import api_view, client_ip, error, read_json, text, too_many
from accounts.models import customer_from_request

from .models import ClubMember


def _registration_id(payload):
    try:
        value = UUID(str(payload.get("registrationId", "")))
    except (ValueError, TypeError, AttributeError):
        return None
    return value if value.version == 4 else None


@api_view({"POST"})
def register(request):
    """Create a Coffee Club card (or return the one this device or account already has)."""
    payload = read_json(request, 4096)
    if payload is None:
        return error("Invalid registration request.")
    registration_id = _registration_id(payload)
    name, email, phone = text(payload, "name", 100), text(payload, "email", 254), text(payload, "phone", 40)
    errors = {}
    if registration_id is None:
        return error("Invalid registration request.")
    if not 1 <= len(name) <= 100:
        errors["name"] = "Enter a name of up to 100 characters."
    if email:
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = "Enter a valid email address."
    if phone and not 8 <= sum(ch.isdigit() for ch in phone) <= 15:
        errors["phone"] = "Enter a phone number with 8 to 15 digits."
    if errors:
        return error("Please check the highlighted details.", 400, errors)
    if too_many("club-register", client_ip(request), 20, 3600):
        return error("Too many cards from this connection. Please try again later.", 429)

    customer = customer_from_request(request)
    existing = ClubMember.objects.filter(registration_id=registration_id).first()
    if existing is None and customer is not None:
        existing = getattr(customer, "club_card", None)
    if existing:
        if customer is not None and existing.customer_id is None and not hasattr(customer, "club_card"):
            existing.customer = customer
            existing.save(update_fields=("customer", "updated_at"))
        return JsonResponse({"card": existing.as_json()}, status=200)

    try:
        with transaction.atomic():
            member = ClubMember.objects.create(
                registration_id=registration_id, name=name, email=email.lower(), phone=phone, customer=customer,
            )
    except IntegrityError:
        member = ClubMember.objects.filter(registration_id=registration_id).first()
        if member is None:
            return error("Could not issue a card. Please try again.", 503)
        return JsonResponse({"card": member.as_json()}, status=200)
    return JsonResponse({"card": member.as_json()}, status=201)


@api_view({"POST"})
def card(request):
    """The current stamps of the card saved on this device."""
    payload = read_json(request, 1024)
    registration_id = _registration_id(payload or {})
    if registration_id is None:
        return error("Invalid card request.")
    member = ClubMember.objects.filter(registration_id=registration_id).first()
    if member is None:
        return error("This card was not found.", 404)
    return JsonResponse({"card": member.as_json()})
