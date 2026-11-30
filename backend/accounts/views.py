"""Website accounts: sign up, log in, log out and "my account", with a bearer token per browser.

The website (Cloudflare Pages) and this API (Render) live on different domains, so a token in the
Authorization header is used instead of a cookie that browsers would block as third-party.
"""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.utils import timezone

from .api import api_view, client_ip, error, read_json, text, too_many
from .models import Customer, CustomerToken, customer_from_request


def account_json(customer):
    card = getattr(customer, "club_card", None)
    orders = customer.orders.prefetch_related("lines").order_by("-created_at")[:10]
    return {
        "customer": {"name": customer.name, "email": customer.email, "phone": customer.phone},
        "card": card.as_json() if card else None,
        "orders": [order.as_json() for order in orders],
    }


def _signed_in(customer, status=200):
    Customer.objects.filter(pk=customer.pk).update(last_login=timezone.now())
    return JsonResponse({"token": CustomerToken.issue(customer), **account_json(customer)}, status=status)


@api_view({"POST"})
def register(request):
    payload = read_json(request)
    if payload is None:
        return error("The request could not be read.")
    name, email = text(payload, "name", 120), text(payload, "email", 254).lower()
    phone, password = text(payload, "phone", 40), str(payload.get("password", ""))
    errors = {}
    if not 1 <= len(name) <= 120:
        errors["name"] = "Enter your full name."
    try:
        validate_email(email)
    except ValidationError:
        errors["email"] = "Enter a valid email address."
    if phone and not 8 <= sum(ch.isdigit() for ch in phone) <= 15:
        errors["phone"] = "Enter a phone number with 8 to 15 digits."
    if len(password) > 128:
        errors["password"] = "Use a password of up to 128 characters."
    else:
        try:
            validate_password(password, Customer(name=name, email=email))
        except ValidationError as exc:
            errors["password"] = " ".join(exc.messages)
    if errors:
        return error("Please check the highlighted details.", 400, errors)
    if too_many("signup", client_ip(request), 10, 3600):
        return error("Too many sign-ups from this connection. Please try again later.", 429)

    customer = Customer(name=name, email=email, phone=phone)
    customer.set_password(password)
    try:
        with transaction.atomic():
            customer.save()
    except IntegrityError:
        return error("Please check the highlighted details.", 400, {"email": "An account with this email already exists. Log in instead."})
    return _signed_in(customer, 201)


@api_view({"POST"})
def login(request):
    payload = read_json(request)
    if payload is None:
        return error("The request could not be read.")
    email, password = text(payload, "email", 254).lower(), str(payload.get("password", ""))[:128]
    if too_many("login-ip", client_ip(request), 30, 900) or too_many("login", email, 8, 900):
        return error("Too many attempts. Wait a few minutes and try again.", 429)
    customer = Customer.objects.filter(email=email, is_active=True).first()
    if customer is None or not customer.check_password(password):
        return error("That email and password don't match an account.", 400)
    return _signed_in(customer)


@api_view({"POST"})
def logout(request):
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        token = CustomerToken.lookup(header[7:].strip())
        if token:
            token.delete()
    return JsonResponse({}, status=200)


@api_view({"GET", "POST"})
def me(request):
    """GET: the account, Coffee Club card and recent orders. POST: update name and phone."""
    customer = customer_from_request(request)
    if customer is None:
        return error("Please log in.", 401)
    if request.method == "POST":
        payload = read_json(request) or {}
        name, phone = text(payload, "name", 120), text(payload, "phone", 40)
        errors = {}
        if not 1 <= len(name) <= 120:
            errors["name"] = "Enter your full name."
        if phone and not 8 <= sum(ch.isdigit() for ch in phone) <= 15:
            errors["phone"] = "Enter a phone number with 8 to 15 digits."
        if errors:
            return error("Please check the highlighted details.", 400, errors)
        customer.name, customer.phone = name, phone
        customer.save(update_fields=("name", "phone"))
    return JsonResponse(account_json(customer))
