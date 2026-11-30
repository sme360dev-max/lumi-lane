import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone

TOKEN_DAYS = 60


class Customer(models.Model):
    """A guest's website account (Login / Sign Up). Separate from staff accounts, which sign in to the admin."""

    name = models.CharField("Name", max_length=120)
    email = models.EmailField("Email", max_length=254, unique=True)
    phone = models.CharField("Phone", max_length=40, blank=True)
    password = models.CharField(max_length=128, editable=False)
    is_active = models.BooleanField("Can sign in", default=True, help_text="Untick to block this account.")
    created_at = models.DateTimeField("Joined", auto_now_add=True)
    last_login = models.DateTimeField("Last signed in", null=True, blank=True, editable=False)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "Customer account"
        verbose_name_plural = "Customer accounts"

    def __str__(self):
        return f"{self.name} <{self.email}>"

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def set_password(self, raw):
        self.password = make_password(raw)

    def check_password(self, raw):
        return bool(self.password) and check_password(raw, self.password)


def _digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


class CustomerToken(models.Model):
    """A signed-in browser. Only a hash of the token is stored; the browser keeps the token itself."""

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="tokens")
    key_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = "Sign-in"

    @classmethod
    def issue(cls, customer):
        raw = secrets.token_urlsafe(32)
        cls.objects.create(customer=customer, key_hash=_digest(raw), expires_at=timezone.now() + timedelta(days=TOKEN_DAYS))
        return raw

    @classmethod
    def lookup(cls, raw):
        """The active token for `raw`, sliding its expiry forward, or None."""
        if not raw or len(raw) > 100:
            return None
        token = cls.objects.select_related("customer").filter(key_hash=_digest(raw)).first()
        now = timezone.now()
        if token is None or token.expires_at <= now or not token.customer.is_active:
            return None
        if now - token.last_used_at > timedelta(hours=1):
            cls.objects.filter(pk=token.pk).update(last_used_at=now, expires_at=now + timedelta(days=TOKEN_DAYS))
        return token


def customer_from_request(request):
    """The signed-in customer from an `Authorization: Bearer <token>` header, or None."""
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = CustomerToken.lookup(header[7:].strip())
    return token.customer if token else None
