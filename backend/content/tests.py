import io
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .defaults import TEXTS
from .models import LoyaltyMilestone, LoyaltyProgram, NewsPost, SiteText
from .publish import OFF, SENT, SOON, request_rebuild


def _png(size=(2400, 1200)):
    out = io.BytesIO()
    Image.new("RGB", size, (200, 120, 80)).save(out, "PNG")
    return SimpleUploadedFile("cover.png", out.getvalue(), content_type="image/png")


class DefaultsTests(TestCase):
    def test_every_default_is_seeded_once(self):
        self.assertEqual(SiteText.objects.count(), len(TEXTS))
        self.assertEqual(len({key for _, key, *_ in TEXTS}), len(TEXTS))
        row = SiteText.objects.get(key="book.title")
        self.assertEqual(row.value, "Keep a seat for you.")
        self.assertFalse(row.is_changed)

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
            reverse("admin:content_sitetext_changelist") + "?page__exact=about",
            reverse("admin:content_newspost_changelist"),
            reverse("admin:content_newspost_add"),
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        program = LoyaltyProgram.load()
        response = self.client.get(reverse("admin:content_loyaltyprogram_changelist"))
        self.assertRedirects(response, reverse("admin:content_loyaltyprogram_change", args=[program.pk]))
        self.assertContains(self.client.get(response["Location"]), "hv-stampcard")

    def test_page_text_opens_on_the_first_page(self):
        response = self.client.get(reverse("admin:content_sitetext_changelist"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("page__exact=home", response["Location"])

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
