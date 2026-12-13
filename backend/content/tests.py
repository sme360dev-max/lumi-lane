import io
import json
import tempfile
from datetime import datetime, timedelta
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from unittest import mock

import requests
from django.apps import apps
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from orders.views import check_pickup

from .forms import DAYS, ContentForm
from .models import LoyaltyMilestone, LoyaltyProgram, NewsPost, Publish, SitePhoto, SiteText
from .pages import HOURS_KEY, IMAGES, PAGES, fields, page, page_fields
from .publish import OFF, SENT, SOON, has_local_website, refresh_local, request_rebuild
from .text import content_version, opening_hours

HOOK = "https://hooks.example.test/secret-hook"


def _png(size=(2400, 1200)):
    out = io.BytesIO()
    Image.new("RGB", size, (200, 120, 80)).save(out, "PNG")
    return SimpleUploadedFile("cover.png", out.getvalue(), content_type="image/png")


class DefaultsTests(TestCase):
    def test_every_default_is_seeded_once(self):
        keys = [field["key"] for p in PAGES for field in page_fields(p)]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(SiteText.objects.count(), len(keys))
        row = SiteText.objects.get(key="book.title")
        self.assertEqual(row.value, "Keep a seat for you.")
        self.assertFalse(row.is_changed)
        self.assertEqual(content_version(), "")

    def test_every_photo_place_is_on_one_page(self):
        self.assertEqual(sorted(slot for p in PAGES for part in p["sections"] for slot in part["images"]), sorted(IMAGES))

    def test_the_website_starts_with_the_same_words(self):
        website = Path(__file__).resolve().parents[2] / "website"
        if not website.exists():
            self.skipTest("the website is not beside the backend here")
        source = "".join((website / "src" / "data" / name).read_text(encoding="utf-8") for name in ("content.ts", "business.ts")).replace("\\'", "'")
        for key, field in fields().items():
            if key != HOURS_KEY:
                with self.subTest(key):
                    self.assertIn(field["default"], source)

    def test_sync_keeps_edits(self):
        from .apps import sync_defaults

        SiteText.objects.filter(key="book.title").update(value="Save me a seat.")
        sync_defaults()
        self.assertEqual(SiteText.objects.get(key="book.title").value, "Save me a seat.")

    def test_sync_follows_new_wording_and_drops_old_keys(self):
        from .apps import sync_defaults

        SiteText.objects.filter(key="book.intro").update(value="Old wording", default_value="Old wording")
        SiteText.objects.create(page="about", key="about.column1", label="Old", value="x", default_value="x")
        sync_defaults()
        self.assertNotEqual(SiteText.objects.get(key="book.intro").value, "Old wording")
        self.assertFalse(SiteText.objects.filter(key="about.column1").exists())

    def test_there_is_one_loyalty_programme(self):
        LoyaltyProgram.load()
        LoyaltyProgram(name="Another").save()
        self.assertEqual(LoyaltyProgram.objects.count(), 1)
        self.assertEqual(LoyaltyProgram.load().name, "Another")


class ApiTests(TestCase):
    def setUp(self):
        self.live = NewsPost.objects.create(title="Winter menu", excerpt="Soups are back.", body="One.\n\nTwo.")
        NewsPost.objects.create(title="Hidden", excerpt="x", is_published=False)
        NewsPost.objects.create(title="Later", excerpt="x", published_at=timezone.now() + timedelta(days=3))

    def test_content_endpoint(self):
        SiteText.objects.filter(key="about.title1").update(value="A café")
        SiteText.objects.filter(key="about.intro").update(value="  ")
        data = self.client.get(reverse("content-all")).json()
        self.assertEqual(data["text"]["about.title1"], "A café")
        self.assertNotIn("about.intro", data["text"])  # blank → the website keeps its own text
        self.assertEqual([p["id"] for p in data["news"]], ["winter-menu"])
        self.assertEqual(data["news"][0]["body"], ["One.", "Two."])
        self.assertIsNone(data["news"][0]["image"])
        self.assertEqual(data["loyalty"]["stampsRequired"], 8)

    def test_loyalty_shape(self):
        program = LoyaltyProgram.load()
        program.stamps_required = 8
        program.reward_value = Decimal("6.50")
        program.min_spend = Decimal("5")
        program.save()
        LoyaltyMilestone.objects.create(program=program, at_stamp=4, title="Half-price pastry")
        data = self.client.get(reverse("loyalty-detail")).json()["loyalty"]
        self.assertEqual(data["stampsRequired"], 8)
        self.assertEqual(data["reward"]["value"], "$6.50")
        self.assertEqual(data["minSpend"], "$5")
        self.assertEqual(data["milestones"], [{"at": 4, "title": "Half-price pastry", "value": None}])

    def test_milestone_must_be_before_the_full_card(self):
        program = LoyaltyProgram.load()
        with self.assertRaises(ValidationError):
            LoyaltyMilestone(program=program, at_stamp=10, title="Too late").full_clean()

    def test_cover_is_served_for_live_posts_only(self):
        self.live.cover = b"RIFF0000WEBP"
        self.live.save()
        response = self.client.get(reverse("news-cover", args=["winter-menu"]) + "?v=1")
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertIn("immutable", response["Cache-Control"])
        hidden = NewsPost.objects.get(title="Hidden")
        hidden.cover = b"x"
        hidden.save()
        self.assertEqual(self.client.get(reverse("news-cover", args=[hidden.slug])).status_code, 404)


class AdminTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("owner", "owner@example.com", "pw-for-tests-only")
        self.client.force_login(self.user)

    def test_screens_open(self):
        for url in (
            reverse("admin:content_newspost_changelist"),
            reverse("admin:content_newspost_add"),
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        program = LoyaltyProgram.load()
        response = self.client.get(reverse("admin:content_loyaltyprogram_changelist"))
        self.assertRedirects(response, reverse("admin:content_loyaltyprogram_change", args=[program.pk]))
        self.assertContains(self.client.get(response["Location"]), "hv-stampcard")

    def test_upload_is_resized_to_webp(self):
        response = self.client.post(reverse("admin:content_newspost_add"), {
            "title": "Opening night", "kind": "event", "excerpt": "Join us.", "body": "",
            "cover_file": _png(), "cover_alt": "Lanterns", "link_url": "", "link_label": "",
            "published_at_0": "01/11/2026", "published_at_1": "09:00:00", "is_published": "on", "slug": "",
        })
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["adminform"].form.errors)
        post = NewsPost.objects.get(slug="opening-night")
        image = Image.open(io.BytesIO(bytes(post.cover)))
        self.assertEqual(image.format, "WEBP")
        self.assertLessEqual(max(image.size), 1600)

    def test_loyalty_can_be_changed(self):
        program = LoyaltyProgram.load()
        url = reverse("admin:content_loyaltyprogram_change", args=[program.pk])
        data = {
            "is_active": "on", "name": "Lumi Rewards", "stamps_required": "8", "stamp_rule": "One per coffee",
            "min_spend": "", "reward_title": "Free coffee", "reward_value": "6", "expiry_days": "",
            "how_it_works": "Ask.", "terms": "Fair use.",
            "milestones-TOTAL_FORMS": "1", "milestones-INITIAL_FORMS": "0",
            "milestones-MIN_NUM_FORMS": "0", "milestones-MAX_NUM_FORMS": "1000",
            "milestones-0-at_stamp": "8", "milestones-0-title": "Too late", "milestones-0-value": "",
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 200)  # bonus at the last stamp is refused
        data["milestones-0-at_stamp"] = "4"
        response = self.client.post(url, data)
        self.assertRedirects(response, url)
        program.refresh_from_db()
        self.assertEqual(program.stamps_required, 8)
        self.assertEqual(program.milestones.get().at_stamp, 4)

    def test_existing_roles_can_edit_the_website(self):
        manager = Group.objects.get(name="Manager")
        self.assertTrue(manager.permissions.filter(codename="change_sitetext").exists())
        self.assertTrue(Group.objects.get(name="View only").permissions.filter(codename="view_newspost").exists())


class RebuildTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(WEBSITE_DEPLOY_HOOK_URL="")
    def test_off_without_a_hook(self):
        self.assertEqual(request_rebuild(), OFF)

    @override_settings(WEBSITE_DEPLOY_HOOK_URL="https://hooks.example.com/build")
    def test_one_build_per_minute(self):
        with mock.patch("content.publish._post") as post, self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(request_rebuild(), SENT)
            self.assertEqual(request_rebuild(), SOON)
            self.assertEqual(request_rebuild(force=True), SENT)
        # The hook is called from a background thread; give it a moment to start.
        for _ in range(50):
            if post.call_count == 2:
                break
            import time

            time.sleep(0.01)
        self.assertEqual(post.call_count, 2)


def picture(size=(900, 700), mode="RGB", kind="JPEG", colour=(120, 40, 40), name="photo.jpg", **options):
    out = io.BytesIO()
    Image.new(mode, size, colour).save(out, kind, **options)
    return SimpleUploadedFile(name, out.getvalue())


def posted(page_id, **changes):
    """Every field of the page as the browser sends it back, with some changed."""
    form = ContentForm(page(page_id))
    data = {}
    for name in form.fields:
        value = form[name].value()
        if name == HOURS_KEY:
            for n, row in enumerate(form.fields[name].prepare_value(value)):
                data.update({f"{name}-{n}-{part}": row[part] for part in row if row[part]})
        elif value not in (None, False):
            data[name] = value
    return {**data, **changes}


class ContentCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_superuser("owner", "owner@example.com", "pw-for-tests-only")

    def setUp(self):
        self.client.force_login(self.owner)

    def save(self, page_id, files=None, **changes):
        return self.client.post(reverse("admin:content_page", args=[page_id]), {**posted(page_id, **changes), **(files or {})})

    def changed(self):
        return {row.key: row.value for row in SiteText.objects.all() if row.is_changed}


class WebsiteContentTests(ContentCase):
    def test_every_page_opens_and_saving_it_untouched_changes_nothing(self):
        self.assertRedirects(self.client.get(reverse("admin:content_sitetext_changelist")), reverse("admin:content_page", args=["venue"]))
        for p in PAGES:
            with self.subTest(p["id"]):
                url = reverse("admin:content_page", args=[p["id"]])
                self.assertEqual(self.client.get(url).status_code, 200)
                self.assertRedirects(self.save(p["id"]), url)
        self.assertEqual(self.changed(), {})
        self.assertEqual(content_version(), "")
        self.assertEqual(self.client.get(reverse("admin:content_page", args=["nowhere"])).status_code, 404)

    def test_a_changed_line_reaches_the_api_and_an_empty_one_goes_back(self):
        self.save("book", **{"book.title": "Save  me a seat."})
        data = self.client.get(reverse("content-all")).json()
        self.assertEqual(data["text"]["book.title"], "Save me a seat.")
        self.assertTrue(data["version"])
        self.assertIn("Book", LogEntry.objects.get().object_repr)
        self.save("book", **{"book.title": ""})
        self.assertEqual(self.changed(), {})

    def test_wrong_lines_are_refused_and_kept_on_screen(self):
        for page_id, key, bad in (
            ("venue", "venue.phone", "call us"), ("venue", "venue.tiktok", "our page"), ("venue", "venue.instagram_handle", "lumi lane"),
            ("home", "home.coffee.line1", "A line much too long to fit beside the dish"),
        ):
            with self.subTest(key):
                self.assertContains(self.save(page_id, **{key: bad}), bad)
        self.assertEqual(self.changed(), {})


class HoursTests(ContentCase):
    def hours(self, **days):
        """The days given as "07:30-16:00"; the others closed."""
        data = {k: v for k, v in posted("venue").items() if not k.startswith(HOURS_KEY)}
        for n, day in enumerate(DAYS):
            opens, _, closes = days.get(day[:3], "-").partition("-")
            data.update({f"{HOURS_KEY}-{n}-open": opens, f"{HOURS_KEY}-{n}-close": closes})
            if day[:3] not in days:
                data[f"{HOURS_KEY}-{n}-closed"] = "on"
        return self.client.post(reverse("admin:content_page", args=["venue"]), data)

    def test_hours_reach_the_website_and_pickup_orders(self):
        self.assertEqual([(len(row["days"]), row["opens"], row["closes"]) for row in opening_hours()], [(6, "07:00", "16:00"), (1, "08:00", "16:00")])
        self.assertEqual(self.hours(**dict.fromkeys(("Tue", "Wed", "Thu", "Fri"), "06:30-17:00"), Sun="08:00-12:15").status_code, 302)
        self.assertEqual(self.client.get(reverse("content-all")).json()["hours"], [
            {"days": ["Tuesday", "Wednesday", "Thursday", "Friday"], "opens": "06:30", "closes": "17:00"},
            {"days": ["Sunday"], "opens": "08:00", "closes": "12:15"},
        ])
        now = timezone.make_aware(datetime(2026, 11, 29, 6))  # a Sunday
        with mock.patch("orders.views.timezone.now", return_value=now):
            self.assertIsNone(check_pickup("2026-11-29T12:00")[1])
            self.assertIn("between 08:00 and 12:00", check_pickup("2026-11-29T12:15")[1])
            self.assertIn("closed that day", check_pickup("2026-11-30T10:00")[1])
            self.assertIsNone(check_pickup("2026-12-01T06:30")[1])

    def test_wrong_hours_are_refused(self):
        for days, problem in (({"Mon": "17:00-07:00"}, "after opening time"), ({"Mon": "07:00-"}, "fill in both times"), ({}, "At least one day")):
            with self.subTest(problem):
                self.assertContains(self.hours(**days), problem)
        self.assertEqual(self.changed(), {})

    def test_edited_hours_from_before_are_carried_over(self):
        SiteText.objects.filter(key=HOURS_KEY).delete()
        for key, value, default in (
            ("venue.hours1.label", "Monday to Friday", "Monday to Saturday"), ("venue.hours1.time", "7:00am to 4:00pm", "7:00am to 4:00pm"),
            ("venue.hours2.label", "Saturday", "Sunday"), ("venue.hours2.time", "8am to 2:30pm", "8:00am to 4:00pm"),
        ):
            SiteText.objects.create(page="venue", key=key, label=key, value=value, default_value=default)
        import_module("content.migrations.0003_website_content").join_opening_hours(apps, None)
        self.assertEqual(json.loads(SiteText.objects.get(key=HOURS_KEY).value), [
            {"days": "Monday – Friday", "open": "7:00am", "close": "4:00pm"}, {"days": "Saturday", "open": "8:00am", "close": "2:30pm"},
        ])


class PhotoTests(ContentCase):
    def test_a_photo_is_cleaned_and_served(self):
        exif = Image.Exif()
        exif[0x0112] = 6  # lying on its side
        exif[0x010F] = "PhoneMaker"
        response = self.save("visit", files={"photo:storefront": picture((3000, 2000), exif=exif)}, **{"alt:storefront": "The counter", "focus:storefront": "50,0"})
        self.assertEqual(response.status_code, 302)
        entry = self.client.get(reverse("content-all")).json()["images"]["storefront"]
        self.assertEqual((entry["alt"], entry["focus"]), ("The counter", [0.5, 0.0]))
        self.client.logout()
        served = self.client.get(entry["url"])
        self.assertEqual(served["Content-Type"], "image/jpeg")
        self.assertIn("immutable", served["Cache-Control"])
        image = Image.open(io.BytesIO(served.content))
        self.assertEqual(image.size, (1600, 2400))
        self.assertFalse(image.getexif())

    def test_bad_photos_are_refused(self):
        self.assertContains(self.save("visit", files={"photo:storefront": picture()}), "Say in a few words")
        for upload in (picture((300, 300)), SimpleUploadedFile("x.jpg", b"not a picture"), SimpleUploadedFile("x.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>")):
            with self.subTest(upload.name):
                self.assertEqual(self.save("visit", files={"photo:storefront": upload}, **{"alt:storefront": "x"}).status_code, 200)
        self.assertFalse(SitePhoto.objects.exists())

    def test_a_dish_needs_a_transparent_background(self):
        self.assertContains(self.save("home", files={"photo:coffee": picture(kind="PNG", name="a.png")}, **{"alt:coffee": "x"}), "transparent background")
        clear = self.save("home", files={"photo:coffee": picture(mode="RGBA", colour=(0, 0, 0, 0), kind="PNG", name="a.png")}, **{"alt:coffee": "x"})
        self.assertEqual(clear.status_code, 302)
        self.assertEqual(SitePhoto.objects.get().content_type, "image/webp")

    def test_focus_changes_the_version_and_remove_goes_back(self):
        self.save("visit", files={"photo:storefront": picture()}, **{"alt:storefront": "x"})
        before = content_version()
        self.save("visit", **{"focus:storefront": "0,50"})
        self.assertNotEqual(content_version(), before)
        self.save("visit", **{"remove:storefront": "on"})
        self.assertFalse(SitePhoto.objects.exists())


class AccessTests(ContentCase):
    def test_roles(self):
        home, state = reverse("admin:content_page", args=["home"]), reverse("admin:content_state")
        for role, opens, saves in (("Menu editor", 200, 302), ("View only", 200, 403), (None, 403, 403)):
            staff = User.objects.create_user(f"staff-{role}", "s@example.com", "pw-for-tests-only", is_staff=True)
            if role:
                staff.groups.add(Group.objects.get(name=role))
            self.client.force_login(staff)
            with self.subTest(role), mock.patch("content.admin.website_state", return_value="live"):
                response = self.client.get(home)
                self.assertEqual(response.status_code, opens)
                self.assertEqual(self.client.get(state).status_code, opens)
                self.assertEqual(self.save("home", **{"home.eyebrow": "Fresh"}).status_code, saves)
                self.assertEqual(self.client.post(reverse("admin:content_publish")).status_code, saves)
                if role == "View only":
                    self.assertNotContains(response, "Change photo")
                    self.assertNotContains(response, 'name="_save"')

    def test_visitors_are_sent_to_sign_in(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("admin:content_page", args=["home"])).status_code, 302)
        self.assertEqual(self.client.post(reverse("content-all")).status_code, 405)


@override_settings(WEBSITE_DEPLOY_HOOK_URL=HOOK, PUBLIC_WEBSITE_URL="https://site.example.test")
class PublishTests(ContentCase):
    def state(self, online):
        answer = mock.Mock(ok=online is not None, json=lambda: {"version": online})
        with mock.patch("content.publish.requests.get", return_value=answer):
            return self.client.get(reverse("admin:content_state")).json()["state"]

    def test_saving_waits_for_publish_and_the_state_follows(self):
        self.assertEqual(self.state(""), "live")
        with mock.patch("content.publish.requests.post", return_value=mock.Mock(ok=True)) as post:
            self.save("home", **{"home.eyebrow": "Fresh"})
            post.assert_not_called()
            self.assertEqual(self.state(""), "waiting")
            self.save("home", _publish="1")
        self.assertEqual(post.call_args.args, (HOOK,))
        self.assertEqual(self.state(""), "building")
        self.assertEqual(self.state(content_version()), "live")

    def test_a_failed_publish_says_so_and_keeps_the_hook_secret(self):
        with mock.patch("content.publish.requests.post", side_effect=requests.ConnectionError(HOOK)), self.assertLogs("content.publish", "ERROR") as logs:
            response = self.client.post(reverse("admin:content_publish"), {"page": "home"}, follow=True)
        self.assertContains(response, "did not answer")
        self.assertNotContains(response, "secret-hook")
        self.assertNotIn("secret-hook", "".join(logs.output))
        self.assertFalse(Publish.objects.get().ok)


@override_settings(DEBUG=True, WEBSITE_DEPLOY_HOOK_URL="")
class LocalWebsiteTests(ContentCase):
    """On a developer's computer, saving runs website/scripts/fetch-content.mjs."""

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.website = Path(folder.name)
        (self.website / "node_modules").mkdir()
        (self.website / "public").mkdir()
        for name, value in (("WEBSITE_DIR", self.website), ("shutil.which", lambda _: "node")):
            patch = mock.patch(f"content.publish.{name}", value)
            patch.start()
            self.addCleanup(patch.stop)

    def pull(self, *args, **kwargs):
        (self.website / "public/content-version.json").write_text(json.dumps({"version": content_version()}))

    def test_saving_updates_the_website_beside_it(self):
        with mock.patch("content.publish.subprocess.run", side_effect=self.pull) as run:
            response = self.client.post(reverse("admin:content_page", args=["venue"]), posted("venue", **{"venue.phone": "0400 000 000"}), follow=True)
        self.assertEqual(run.call_args.kwargs["cwd"], self.website)
        self.assertContains(response, "Saved.")
        self.assertNotContains(response, "was not updated")

    def test_a_pull_that_kept_the_old_copy_is_reported(self):
        self.pull()
        with mock.patch("content.publish.subprocess.run"):
            response = self.client.post(reverse("admin:content_page", args=["venue"]), posted("venue", **{"venue.phone": "0400 000 000"}), follow=True)
        self.assertContains(response, "Saved.")
        self.assertContains(response, "was not updated")

    def test_a_failing_script_does_not_break_saving(self):
        with mock.patch("content.publish.subprocess.run", side_effect=OSError("no")), self.assertLogs("content.publish", "ERROR"):
            self.assertFalse(refresh_local())

    def test_only_in_development_and_without_publish(self):
        self.assertTrue(has_local_website())
        with override_settings(DEBUG=False):
            self.assertFalse(has_local_website())
        with override_settings(WEBSITE_DEPLOY_HOOK_URL=HOOK):
            self.assertFalse(has_local_website())
