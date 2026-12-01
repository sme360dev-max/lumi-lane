"""The easy-mode admin: quick tabs, one-click next steps, plain forms and confirmations."""

from datetime import time, timedelta

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import BookingRequest


def booking(days=1, status=BookingRequest.Status.NEW, **extra):
    return BookingRequest.objects.create(
        name=extra.pop("name", "Sam Lee"), email="sam@example.com", phone="0400 000 000", guests=2,
        date=timezone.localdate() + timedelta(days=days), time=time(12, 30), status=status, **extra,
    )


class BookingListTests(TestCase):
    def setUp(self):
        User.objects.create_superuser("boss", "boss@example.com", "pw")
        self.client.login(username="boss", password="pw")
        self.url = reverse("admin:bookings_bookingrequest_changelist")

    def test_list_has_tabs_next_step_and_no_django_jargon(self):
        booking()
        response = self.client.get(self.url)
        self.assertContains(response, "hv-quick-tabs")
        self.assertContains(response, "Needs a reply")
        self.assertContains(response, 'name="_next_step"')
        self.assertContains(response, 'placeholder="Search by guest name, email or phone"')
        self.assertContains(response, "<title>Table requests ·")
        self.assertNotContains(response, "Select Table request to change")
        self.assertNotContains(response, "Show counts")
        self.assertNotContains(response, 'class="xfull"')  # no date drill-down bar

    def test_show_tabs_filter_the_list(self):
        booking(days=0, name="Today Guest", status=BookingRequest.Status.CONFIRMED)
        booking(days=3, name="Later Guest")
        booking(days=-2, name="Past Guest", status=BookingRequest.Status.CONFIRMED)
        cases = {
            "reply": ({"Later Guest"}, {"Today Guest", "Past Guest"}),
            "today": ({"Today Guest"}, {"Later Guest", "Past Guest"}),
            "upcoming": ({"Today Guest", "Later Guest"}, {"Past Guest"}),
            "past": ({"Past Guest"}, {"Today Guest", "Later Guest"}),
        }
        for show, (shown, hidden) in cases.items():
            response = self.client.get(self.url, {"show": show})
            for name in shown:
                self.assertContains(response, name, msg_prefix=show)
            for name in hidden:
                self.assertNotContains(response, name, msg_prefix=show)

    def test_empty_list_says_so(self):
        response = self.client.get(self.url)
        self.assertContains(response, "Nothing here yet.")
        response = self.client.get(self.url, {"q": "nobody"})
        self.assertContains(response, "Nothing found for “nobody”")


class NextStepTests(TestCase):
    def setUp(self):
        User.objects.create_superuser("boss", "boss@example.com", "pw")
        self.client.login(username="boss", password="pw")
        self.booking = booking()
        self.url = reverse("admin:bookings_bookingrequest_next_step", args=[self.booking.pk])

    def test_confirms_and_goes_back(self):
        response = self.client.post(self.url, {"_next_step": "confirmed"}, HTTP_REFERER="http://testserver/admin/bookings/bookingrequest/?show=reply")
        self.assertRedirects(response, "http://testserver/admin/bookings/bookingrequest/?show=reply", fetch_redirect_response=False)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, BookingRequest.Status.CONFIRMED)

    def test_get_is_refused(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_a_stale_button_changes_nothing(self):
        self.booking.status = BookingRequest.Status.CANCELLED
        self.booking.save()
        self.client.post(self.url, {"_next_step": "confirmed"})
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, BookingRequest.Status.CANCELLED)

    def test_view_only_staff_cannot_use_it(self):
        viewer = User.objects.create_user("viewer", password="pw", is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(codename="view_bookingrequest"))
        self.client.force_login(viewer)
        listing = self.client.get(reverse("admin:bookings_bookingrequest_changelist"))
        self.assertNotContains(listing, 'name="_next_step"')
        self.assertEqual(self.client.post(self.url, {"_next_step": "confirmed"}).status_code, 403)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, BookingRequest.Status.NEW)


class FormTests(TestCase):
    def setUp(self):
        User.objects.create_superuser("boss", "boss@example.com", "pw")
        self.client.login(username="boss", password="pw")

    def test_change_form_is_plain(self):
        item = booking()
        response = self.client.get(reverse("admin:bookings_bookingrequest_change", args=[item.pk]))
        self.assertContains(response, 'type="date"')
        self.assertContains(response, 'type="time"')
        self.assertContains(response, 'value="Save changes"')
        self.assertNotContains(response, "_continue")
        self.assertNotContains(response, "_addanother")
        self.assertNotContains(response, 'name="status"')  # the buttons at the top change it

    def test_phone_booking_saves_from_native_pickers(self):
        day = timezone.localdate() + timedelta(days=5)
        response = self.client.post(reverse("admin:bookings_bookingrequest_add"), {
            "date": day.isoformat(), "time": "18:45", "guests": 4, "notes": "",
            "name": "Phone Guest", "email": "phone@example.com", "phone": "0400 111 222", "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        saved = BookingRequest.objects.get(name="Phone Guest")
        self.assertEqual((saved.date, saved.time), (day, time(18, 45)))

    def test_delete_page_is_plain(self):
        item = booking()
        response = self.client.get(reverse("admin:bookings_bookingrequest_delete", args=[item.pk]))
        self.assertContains(response, "Delete this Table request?")
        self.assertContains(response, "can’t be undone")
        self.assertContains(response, 'value="Yes, delete"')

    def test_news_post_datetime_uses_native_pickers(self):
        response = self.client.get(reverse("admin:content_newspost_add"))
        self.assertContains(response, "Write a post")
        self.assertContains(response, "hv-datetime")

    def test_booking_name_reads_as_words(self):
        item = booking()
        self.assertRegex(str(item), r"^Sam Lee · [A-Z][a-z]{2} \d{1,2} [A-Z][a-z]{2}, 12:30 PM · 2 guests$")

    def test_dashboard_cards_link_to_the_work(self):
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "?show=reply")
        self.assertContains(response, "?show=today")
