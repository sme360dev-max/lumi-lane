import json
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from content.models import LoyaltyMilestone, LoyaltyProgram
from loyalty.models import ClubMember, StampEvent
from menu.models import MenuCategory, MenuItem, MenuSection, PriceOption
from orders.models import Order

from .models import Customer, CustomerToken

PASSWORD = "brunch-on-the-lane-42"


def post(client, url, data, token=None):
    headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
    return client.post(url, json.dumps(data), content_type="application/json", **headers)


class AccountApiTests(TestCase):
    def setUp(self):
        cache.clear()

    def signup(self, **extra):
        data = {"name": "Sam Lee", "email": "Sam@Example.com", "password": PASSWORD, **extra}
        return post(self.client, reverse("account-register"), data)

    def test_signup_login_me_logout(self):
        response = self.signup()
        self.assertEqual(response.status_code, 201)
        token = response.json()["token"]
        self.assertEqual(response.json()["customer"]["email"], "sam@example.com")
        self.assertNotIn(token, CustomerToken.objects.values_list("key_hash", flat=True))  # only a hash is kept

        me = self.client.get(reverse("account-me"), HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(me.json()["customer"]["name"], "Sam Lee")

        login = post(self.client, reverse("account-login"), {"email": "SAM@example.com", "password": PASSWORD})
        self.assertEqual(login.status_code, 200)

        post(self.client, reverse("account-logout"), {}, token)
        self.assertEqual(self.client.get(reverse("account-me"), HTTP_AUTHORIZATION=f"Bearer {token}").status_code, 401)

    def test_signup_checks(self):
        self.signup()
        again = self.signup()
        self.assertEqual(again.status_code, 400)
        self.assertIn("email", again.json()["errors"])
        weak = post(self.client, reverse("account-register"), {"name": "A", "email": "a@example.com", "password": "123"})
        self.assertIn("password", weak.json()["errors"])

    def test_wrong_password_and_throttle(self):
        self.signup()
        for _ in range(8):
            bad = post(self.client, reverse("account-login"), {"email": "sam@example.com", "password": "nope"})
            self.assertEqual(bad.status_code, 400)
        blocked = post(self.client, reverse("account-login"), {"email": "sam@example.com", "password": PASSWORD})
        self.assertEqual(blocked.status_code, 429)

    def test_cors_allows_the_token_header(self):
        response = self.client.options(reverse("account-me"), HTTP_ORIGIN="http://localhost:3000")
        self.assertIn("Authorization", response["Access-Control-Allow-Headers"])

    def test_staff_sees_customers_but_cannot_add(self):
        self.signup()
        admin = User.objects.create_superuser("owner", "owner@example.com", "pw-for-tests-only")
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse("admin:accounts_customer_changelist")), "sam@example.com")
        self.assertEqual(self.client.get(reverse("admin:accounts_customer_add")).status_code, 403)


class CoffeeClubTests(TestCase):
    def setUp(self):
        cache.clear()
        program = LoyaltyProgram.load()
        program.stamps_required = 3
        program.save()
        LoyaltyMilestone.objects.create(program=program, at_stamp=2, title="Half-price pastry")

    def register(self, token=None, registration=None):
        data = {"registrationId": str(registration or uuid.uuid4()), "name": "Kim", "email": "kim@example.com",
                "phone": "0412 345 678"}
        return post(self.client, reverse("loyalty-register"), data, token)

    def test_register_is_idempotent_per_device(self):
        registration = uuid.uuid4()
        first = self.register(registration=registration)
        self.assertEqual(first.status_code, 201)
        card = first.json()["card"]
        self.assertRegex(card["code"], r"^LL[0-9A-F]{10}$")
        self.assertEqual(card["stampsRequired"], 3)
        self.assertEqual(self.register(registration=registration).json()["card"]["code"], card["code"])
        refreshed = post(self.client, reverse("loyalty-card"), {"registrationId": str(registration)})
        self.assertEqual(refreshed.json()["card"]["stamps"], 0)

    def test_card_follows_the_account(self):
        signup = post(self.client, reverse("account-register"),
                      {"name": "Kim", "email": "kim@example.com", "password": PASSWORD})
        token = signup.json()["token"]
        code = self.register(token).json()["card"]["code"]
        # A second device signed in to the same account gets the same card back.
        self.assertEqual(self.register(token).json()["card"]["code"], code)
        me = self.client.get(reverse("account-me"), HTTP_AUTHORIZATION=f"Bearer {token}").json()
        self.assertEqual(me["card"]["code"], code)

    def test_stamps_fill_the_card_and_rewards_are_used(self):
        member = ClubMember.objects.create(name="Kim")
        self.assertFalse(member.add_stamp())
        self.assertFalse(member.add_stamp())
        self.assertEqual(member.as_json()["bonusNow"], "Half-price pastry")
        self.assertTrue(member.add_stamp())
        member.refresh_from_db()
        self.assertEqual((member.stamps, member.rewards_available), (0, 1))
        self.assertTrue(member.redeem())
        self.assertFalse(member.redeem())
        self.assertEqual(StampEvent.objects.filter(member=member, kind="redeem").count(), 1)

    def test_staff_stamp_buttons_and_scan(self):
        member = ClubMember.objects.create(name="Kim")
        admin = User.objects.create_superuser("owner", "owner@example.com", "pw-for-tests-only")
        self.client.force_login(admin)
        url = reverse("admin:loyalty_clubmember_change", args=[member.pk])
        self.assertContains(self.client.get(url), "Add a stamp")
        self.client.post(url, {"_card": "stamp"})
        member.refresh_from_db()
        self.assertEqual(member.stamps, 1)
        self.assertEqual(StampEvent.objects.get().staff, admin)
        scan = self.client.get(reverse("admin:loyalty_clubmember_changelist") + f"?q={member.code.lower()}")
        self.assertRedirects(scan, url)


@override_settings(BOOKING_NOTIFICATION_EMAIL="venue@example.com")
class OrderTests(TestCase):
    def setUp(self):
        cache.clear()
        brunch = MenuCategory.objects.create(slug="t-brunch", name="Brunch")
        section = MenuSection.objects.create(category=brunch, title="All Day")
        self.eggs = MenuItem.objects.create(section=section, name="Eggs", price=Decimal("14.90"))
        bar = MenuCategory.objects.create(slug="t-bar", name="Bar")
        wine = MenuSection.objects.create(category=bar, title="Red", kind=MenuSection.Kind.WINE)
        self.shiraz = MenuItem.objects.create(section=wine, name="Shiraz", glass_price=Decimal("12"), bottle_price=Decimal("48"))
        acai = MenuCategory.objects.create(slug="t-acai", name="Acai")
        bowls = MenuSection.objects.create(category=acai, title="Bowls", kind=MenuSection.Kind.ACAI)
        self.bowl = MenuItem.objects.create(section=bowls, name="Tropical", description="Mango")
        table = MenuSection.objects.create(category=acai, kind=MenuSection.Kind.PRICING)
        PriceOption.objects.create(section=table, group="Takeaway", label="Small", price=Decimal("16.90"))

    def pickup(self, days=1, hour=10):
        day = timezone.localdate() + timedelta(days=days)
        return datetime.combine(day, datetime.min.time()).replace(hour=hour).isoformat(timespec="minutes")

    def order(self, lines, **extra):
        data = {"requestId": str(uuid.uuid4()), "name": "Kim", "email": "kim@example.com", "phone": "0412 345 678",
                "pickupAt": self.pickup(), "lines": lines, **extra}
        with self.captureOnCommitCallbacks(execute=True):
            return post(self.client, reverse("order-create"), data)

    def test_prices_come_from_the_menu(self):
        lines = [
            {"key": json.dumps([self.eggs.slug, "standard"]), "quantity": 2},
            {"key": json.dumps([self.shiraz.slug, "bottle"]), "quantity": 1},
            {"key": json.dumps([self.bowl.slug, json.dumps(["Takeaway", "Small"])]), "quantity": 1},
        ]
        response = self.order(lines, totalCents=1)  # a price sent by the browser is ignored
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["order"]["totalCents"], 2 * 1490 + 4800 + 1690)
        self.assertEqual(Order.objects.get().lines.count(), 3)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("pay at the counter", mail.outbox[0].body)

    def test_sold_out_items_and_bad_times_are_refused(self):
        self.eggs.is_available = False
        self.eggs.save()
        response = self.order([{"key": json.dumps([self.eggs.slug, "standard"]), "quantity": 1}],
                              pickupAt=self.pickup(hour=22))
        errors = response.json()["errors"]
        self.assertIn("lines", errors)
        self.assertIn("pickupAt", errors)
        self.assertFalse(Order.objects.exists())

    def test_signed_in_orders_show_on_the_account(self):
        token = post(self.client, reverse("account-register"),
                     {"name": "Kim", "email": "kim@example.com", "password": PASSWORD}).json()["token"]
        data = {"requestId": str(uuid.uuid4()), "name": "Kim", "email": "kim@example.com", "phone": "0412 345 678",
                "pickupAt": self.pickup(), "lines": [{"key": json.dumps([self.eggs.slug, "standard"]), "quantity": 1}]}
        post(self.client, reverse("order-create"), data, token)
        me = self.client.get(reverse("account-me"), HTTP_AUTHORIZATION=f"Bearer {token}").json()
        self.assertEqual(me["orders"][0]["totalCents"], 1490)
        again = post(self.client, reverse("order-create"), data, token)  # a retry does not double the order
        self.assertEqual(again.status_code, 200)
        self.assertEqual(Order.objects.count(), 1)

    def test_admin_status_buttons(self):
        self.order([{"key": json.dumps([self.eggs.slug, "standard"]), "quantity": 1}])
        order = Order.objects.get()
        admin = User.objects.create_superuser("owner", "owner@example.com", "pw-for-tests-only")
        self.client.force_login(admin)
        url = reverse("admin:orders_order_change", args=[order.pk])
        page = self.client.get(url)
        self.assertContains(page, "Ready for pickup")
        form = page.context["adminform"].form
        data = {k: v for k, v in form.initial.items() if v is not None}
        data.update({
            "pickup_at_0": timezone.localtime(order.pickup_at).strftime("%d/%m/%Y"),
            "pickup_at_1": timezone.localtime(order.pickup_at).strftime("%H:%M:%S"),
            "_status": "ready",
        })
        data.pop("pickup_at", None)
        data.pop("customer", None)
        self.client.post(url, data)
        order.refresh_from_db()
        self.assertEqual(order.status, "ready")
        self.assertContains(self.client.get(reverse("admin:index")), "Pickup orders")
