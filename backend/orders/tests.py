from datetime import timedelta

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Order, OrderLine


class KitchenTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser("boss", "boss@example.com", "pw-for-tests-only")
        self.client.force_login(self.boss)
        self.today = self._order(timezone.now() + timedelta(minutes=30), notes="No onions")
        self.later = self._order(timezone.now() + timedelta(days=3))

    def _order(self, pickup_at, **extra):
        order = Order.objects.create(
            name="Sam Guest", email="sam@example.com", phone="0400 000 000", pickup_at=pickup_at, total_cents=1250, **extra
        )
        OrderLine.objects.create(order=order, name="Flat white", variant="Oat", unit_cents=500, quantity=2, line_cents=1000)
        OrderLine.objects.create(order=order, name="Banana bread", unit_cents=250, quantity=1, line_cents=250)
        return order

    def _print(self, order, **data):
        return self.client.post(reverse("admin:orders_order_kitchen_print", args=[order.pk]), data,
                                HTTP_ACCEPT="application/json")

    def test_screen_and_feed(self):
        self.assertContains(self.client.get(reverse("admin:orders_order_kitchen")), "Kitchen screen")
        data = self.client.get(reverse("admin:orders_order_kitchen_feed")).json()
        ids = [o["id"] for o in data["orders"]]
        self.assertEqual(ids, [self.today.pk])  # a later day's order waits for its day
        self.assertEqual(data["later"], 1)
        first = data["orders"][0]
        self.assertFalse(first["printed"])
        self.assertEqual(first["lines"][0], {"qty": 2, "name": "Flat white", "option": "Oat"})
        self.assertEqual(first["next"], {"status": "preparing", "label": "Start preparing"})

    def test_feed_hides_closed_orders(self):
        self.today.status = Order.Status.COLLECTED
        self.today.save()
        self.assertEqual(self.client.get(reverse("admin:orders_order_kitchen_feed")).json()["orders"], [])

    def test_auto_print_happens_once_across_screens(self):
        self.assertEqual(self._print(self.today, auto="1").json(), {"print": True, "copy": False})
        self.assertEqual(self._print(self.today, auto="1").json(), {"print": False, "copy": False})
        self.today.refresh_from_db()
        self.assertIsNotNone(self.today.kitchen_printed_at)
        # Printing by hand always prints, as a copy after the first time.
        self.assertEqual(self._print(self.today).json(), {"print": True, "copy": True})

    def test_order_page_button_opens_the_ticket(self):
        response = self.client.post(reverse("admin:orders_order_kitchen_print", args=[self.later.pk]))
        self.assertRedirects(response, reverse("admin:orders_order_kitchen_ticket", args=[self.later.pk]) + "?autoprint=1",
                             fetch_redirect_response=False)
        self.assertContains(self.client.get(reverse("admin:orders_order_change", args=[self.later.pk])), "Print kitchen ticket again")

    def test_ticket(self):
        response = self.client.get(reverse("admin:orders_order_kitchen_ticket", args=[self.today.pk]) + "?copy=1")
        self.assertEqual(response["X-Frame-Options"], "SAMEORIGIN")  # printed from the screen's hidden frame
        for text in (self.today.number, "Flat white", "Oat", "No onions", "COPY", "$12.50"):
            self.assertContains(response, text)
        self.assertNotContains(response, 'addEventListener("load"')
        self.assertContains(self.client.get(reverse("admin:orders_order_kitchen_ticket", args=[self.today.pk]) + "?autoprint=1"),
                            'addEventListener("load"')

    def test_print_needs_post(self):
        self.assertEqual(self.client.get(reverse("admin:orders_order_kitchen_print", args=[self.today.pk])).status_code, 405)

    def test_next_step(self):
        url = reverse("admin:orders_order_kitchen_status", args=[self.today.pk])
        self.assertTrue(self.client.post(url, {"status": "preparing"}).json()["ok"])
        self.assertEqual(self.client.post(url, {"status": "preparing"}).status_code, 409)  # another screen got there first
        self.today.refresh_from_db()
        self.assertEqual(self.today.status, Order.Status.PREPARING)

    def test_view_only_staff_can_watch_and_print_but_not_move_orders(self):
        viewer = User.objects.create_user("viewer", password="pw-for-tests-only", is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(codename="view_order"))
        self.client.force_login(viewer)
        data = self.client.get(reverse("admin:orders_order_kitchen_feed")).json()
        self.assertIsNone(data["orders"][0]["next"])
        self.assertTrue(self._print(self.today, auto="1").json()["print"])
        url = reverse("admin:orders_order_kitchen_status", args=[self.today.pk])
        self.assertEqual(self.client.post(url, {"status": "preparing"}).status_code, 403)

    def test_staff_without_order_access_and_guests_are_kept_out(self):
        User.objects.create_user("cook", password="pw-for-tests-only", is_staff=True)
        self.client.force_login(User.objects.get(username="cook"))
        self.assertEqual(self.client.get(reverse("admin:orders_order_kitchen_feed")).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("admin:orders_order_kitchen_feed")).status_code, 302)
