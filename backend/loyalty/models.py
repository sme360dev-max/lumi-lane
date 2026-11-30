import secrets
import uuid

from django.conf import settings
from django.db import models, transaction
from django.db.models import F


def new_code():
    """A card number such as LL3F09A1C2B7: printed under the barcode and typed or scanned at the counter."""
    return "LL" + secrets.token_hex(5).upper()


class ClubMember(models.Model):
    """A Coffee Club card. Guests create one on the website; staff add stamps at the counter."""

    registration_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    code = models.CharField("Card number", max_length=12, unique=True, editable=False)
    name = models.CharField("Name", max_length=100)
    email = models.EmailField("Email", max_length=254, blank=True)
    phone = models.CharField("Phone", max_length=40, blank=True)
    customer = models.OneToOneField(
        "accounts.Customer", verbose_name="Website account", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="club_card",
    )
    stamps = models.PositiveSmallIntegerField("Stamps on the card", default=0)
    rewards_available = models.PositiveSmallIntegerField("Rewards ready", default=0)
    rewards_redeemed = models.PositiveIntegerField("Rewards used", default=0)
    joined_at = models.DateTimeField("Joined", auto_now_add=True)
    updated_at = models.DateTimeField("Updated", auto_now=True)

    class Meta:
        ordering = ("-joined_at",)
        verbose_name = "Coffee Club member"
        verbose_name_plural = "Coffee Club members"

    def __str__(self):
        return f"{self.name} · {self.code}"

    def save(self, *args, **kwargs):
        if not self.code:
            code = new_code()
            while ClubMember.objects.filter(code=code).exists():
                code = new_code()
            self.code = code
        super().save(*args, **kwargs)

    @staticmethod
    def program():
        from content.models import LoyaltyProgram

        return LoyaltyProgram.load()

    def add_stamp(self, staff=None):
        """One stamp; a full card turns into a reward and starts again. Returns True when a reward was earned."""
        target = self.program().stamps_required
        with transaction.atomic():
            member = ClubMember.objects.select_for_update().get(pk=self.pk)
            member.stamps += 1
            earned = member.stamps >= target
            if earned:
                member.stamps = 0
                member.rewards_available += 1
            member.save(update_fields=("stamps", "rewards_available", "updated_at"))
            StampEvent.objects.create(member=member, kind=StampEvent.Kind.STAMP, staff=staff)
            if earned:
                StampEvent.objects.create(member=member, kind=StampEvent.Kind.REWARD, staff=staff)
        self.stamps, self.rewards_available = member.stamps, member.rewards_available
        return earned

    def redeem(self, staff=None):
        """Use one ready reward. Returns False when there is none."""
        with transaction.atomic():
            updated = ClubMember.objects.filter(pk=self.pk, rewards_available__gt=0).update(
                rewards_available=F("rewards_available") - 1, rewards_redeemed=F("rewards_redeemed") + 1,
            )
            if updated:
                StampEvent.objects.create(member_id=self.pk, kind=StampEvent.Kind.REDEEM, staff=staff)
        self.refresh_from_db(fields=("rewards_available", "rewards_redeemed"))
        return bool(updated)

    def as_json(self):
        program = self.program()
        bonus = {m.at_stamp: m.title for m in program.milestones.all()}
        return {
            "registrationId": str(self.registration_id),  # lets this device refresh the card later
            "code": self.code,
            "name": self.name,
            "stamps": self.stamps,
            "stampsRequired": program.stamps_required,
            "rewardsAvailable": self.rewards_available,
            "rewardTitle": program.reward_title,
            "bonusNow": bonus.get(self.stamps) if self.stamps else None,
            "active": program.is_active,
        }


class StampEvent(models.Model):
    """The card's history: who stamped it, when a reward was earned and when one was used."""

    class Kind(models.TextChoices):
        STAMP = "stamp", "Stamp added"
        REWARD = "reward", "Reward earned"
        REDEEM = "redeem", "Reward used"

    member = models.ForeignKey(ClubMember, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField("What happened", max_length=10, choices=Kind.choices)
    staff = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="By", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField("When", auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "Card history"
        verbose_name_plural = "Card history"

    def __str__(self):
        return f"{self.get_kind_display()} · {self.member.code}"
