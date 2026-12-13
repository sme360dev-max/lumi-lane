from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

MONEY = {"max_digits": 8, "decimal_places": 2, "validators": [MinValueValidator(Decimal("0"))]}


def money(value):
    """$6.5 → "$6.50", $10 → "$10"."""
    if value is None:
        return ""
    return f"${value:.0f}" if value == value.to_integral_value() else f"${value:.2f}"


class SiteText(models.Model):
    """One line of the website, with its original. Which lines there are is set in content/pages.py."""

    page = models.CharField("Page", max_length=20)
    key = models.CharField("Code", max_length=60, unique=True, editable=False)
    label = models.CharField("Where it shows", max_length=120, editable=False)
    value = models.TextField("Text", blank=True)
    default_value = models.TextField("Original text", blank=True, editable=False)
    multiline = models.BooleanField(default=False, editable=False)
    help_text = models.CharField(max_length=255, blank=True, editable=False)
    order = models.PositiveSmallIntegerField(default=0, editable=False)
    updated_at = models.DateTimeField("Updated", auto_now=True)

    class Meta:
        ordering = ("order", "id")
        verbose_name = "Website content"
        verbose_name_plural = "Website content"

    def __str__(self):
        return f"{self.page} · {self.label}"

    @property
    def is_changed(self):
        return self.value.strip() != self.default_value.strip()


class SitePhoto(models.Model):
    """A photo uploaded for a place on the website (`slot`, from content/pages.py), kept in the database: the
    disk on Render's free plan is wiped on every deploy. The website's build downloads it and prepares the
    sizes it shows, so visitors never load it from here. Without a row the website shows its own photo."""

    slot = models.CharField(max_length=60, unique=True)
    data = models.BinaryField()
    content_type = models.CharField(max_length=20)
    digest = models.CharField(max_length=64, db_index=True)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    # which part stays in view when the photo is cropped to its place, in % from the left and the top
    focus_x = models.PositiveSmallIntegerField(default=50)
    focus_y = models.PositiveSmallIntegerField(default=50)
    alt = models.CharField("Description", max_length=160, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("slot",)

    def __str__(self):
        return self.slot


class Publish(models.Model):
    """Each press of Publish: which version of the content, by whom, and whether the website's host took it."""

    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    version = models.CharField(max_length=16, blank=True)
    ok = models.BooleanField(default=False)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name_plural = "publishes"


class NewsPost(models.Model):
    """A story on the website's News page: a new dish, an event, an offer or press coverage."""

    class Kind(models.TextChoices):
        NEWS = "news", "News"
        EVENT = "event", "Event"
        OFFER = "offer", "Offer"
        PRESS = "press", "In the press"

    title = models.CharField("Title", max_length=140)
    slug = models.SlugField(
        "Link code", max_length=150, unique=True, blank=True,
        help_text="Used in the link, e.g. /news/#winter-menu. Leave blank to make it from the title.",
    )
    kind = models.CharField("Type", max_length=10, choices=Kind.choices, default=Kind.NEWS)
    excerpt = models.CharField(
        "Summary", max_length=280, blank=True, help_text="One or two sentences shown before “Read more”."
    )
    body = models.TextField("Story", blank=True, help_text="Leave an empty line between paragraphs.")
    cover = models.BinaryField("Cover image", null=True, blank=True, editable=False)
    cover_alt = models.CharField(
        "Image description", max_length=160, blank=True,
        help_text="What the photo shows, for screen readers, e.g. “Iced latte on the counter”.",
    )
    link_url = models.URLField(
        "Link", blank=True, help_text="Optional: the newspaper article, event page or Instagram post."
    )
    link_label = models.CharField("Link text", max_length=60, blank=True, help_text="e.g. Read the article")
    published_at = models.DateTimeField(
        "Publish date", default=timezone.now, help_text="A future date keeps the post hidden until then."
    )
    is_published = models.BooleanField("Published", default=True)
    is_pinned = models.BooleanField("Pinned to top", default=False)
    created_at = models.DateTimeField("Created", auto_now_add=True)
    updated_at = models.DateTimeField("Updated", auto_now=True)

    class Meta:
        ordering = ("-is_pinned", "-published_at", "-id")
        verbose_name = "News post"
        verbose_name_plural = "News posts"

    def __str__(self):
        return self.title

    @property
    def has_cover(self):
        return bool(self.cover)

    @property
    def is_live(self):
        return self.is_published and self.published_at <= timezone.now()

    def clean(self):
        if self.link_url and not self.link_label.strip():
            self.link_label = "Read more"
        if not self.excerpt.strip() and not self.body.strip():
            raise ValidationError({"excerpt": "Write a summary or a story."})

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:140] or "post"
            slug, n = base, 2
            while NewsPost.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)


class LoyaltyProgram(models.Model):
    """The stamp-card policy shown on the website's Coffee Club page. There is only ever one."""

    is_active = models.BooleanField(
        "Programme is running", default=True, help_text="Untick to pause it. The Coffee Club page then says so."
    )
    name = models.CharField("Programme name", max_length=80, default="Coffee Club")
    stamps_required = models.PositiveSmallIntegerField(
        "Stamps for the reward", default=8,
        validators=[MinValueValidator(2), MaxValueValidator(30)],
        help_text="How many visits (stamps) fill a card, e.g. 8 or 10. Between 2 and 30.",
    )
    stamp_rule = models.CharField(
        "How a stamp is earned", max_length=160, default="One stamp for every coffee or drink you buy.",
    )
    min_spend = models.DecimalField(
        "Minimum spend per stamp (AUD)", null=True, blank=True,
        help_text="Optional, e.g. 5.00. Leave blank for no minimum.", **MONEY,
    )
    reward_title = models.CharField(
        "Reward for a full card", max_length=120, default="One coffee on us",
    )
    reward_value = models.DecimalField(
        "Reward worth up to (AUD)", null=True, blank=True,
        help_text="Optional cap, e.g. 6.50. Leave blank for no cap.", **MONEY,
    )
    expiry_days = models.PositiveSmallIntegerField(
        "Card expires after (days)", null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(3650)],
        help_text="Optional. Leave blank if cards never expire.",
    )
    how_it_works = models.TextField(
        "How it works", blank=True,
        default=(
            "Sign up for a Coffee Club card on this page.\n\n"
            "Show your card at the counter and collect a stamp each visit.\n\n"
            "Fill the card and your next coffee is on us."
        ),
        help_text="Steps shown on the Coffee Club page. Leave an empty line between steps.",
    )
    terms = models.TextField(
        "Terms & conditions", blank=True,
        default=(
            "One stamp per visit.\n\n"
            "Rewards cannot be exchanged for cash.\n\n"
            "Lumi Lane may change or end the programme at any time."
        ),
        help_text="Leave an empty line between points.",
    )
    updated_at = models.DateTimeField("Updated", auto_now=True)

    class Meta:
        verbose_name = "Loyalty programme"
        verbose_name_plural = "Loyalty programme"

    def __str__(self):
        return self.name

    @classmethod
    def load(cls):
        program, _ = cls.objects.get_or_create(pk=1)
        return program

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def summary(self):
        """“Collect 10 stamps → A free coffee of your choice (up to $6.50)”."""
        reward = self.reward_title
        if self.reward_value is not None:
            reward += f" (up to {money(self.reward_value)})"
        return f"Collect {self.stamps_required} stamps → {reward}"


class LoyaltyMilestone(models.Model):
    """A smaller treat part-way along the card, e.g. stamp 5 → half-price pastry."""

    program = models.ForeignKey(LoyaltyProgram, on_delete=models.CASCADE, related_name="milestones")
    at_stamp = models.PositiveSmallIntegerField("At stamp", validators=[MinValueValidator(1)])
    title = models.CharField("Reward", max_length=120)
    value = models.DecimalField("Worth up to (AUD)", null=True, blank=True, **MONEY)

    class Meta:
        ordering = ("at_stamp", "id")
        verbose_name = "Bonus reward"
        verbose_name_plural = "Bonus rewards along the card"
        constraints = [models.UniqueConstraint(fields=("program", "at_stamp"), name="one_bonus_per_stamp")]

    def __str__(self):
        return f"Stamp {self.at_stamp}: {self.title}"

    def clean(self):
        program = getattr(self, "program", None)
        if program and self.at_stamp and self.at_stamp >= program.stamps_required:
            raise ValidationError(
                {"at_stamp": f"Must be below {program.stamps_required}: the full card already earns the main reward."}
            )
