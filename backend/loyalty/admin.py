from django.contrib import admin, messages
from django.http import HttpResponseRedirect
from django.utils.formats import date_format
from django.utils.html import format_html

from .models import ClubMember, StampEvent


class HistoryInline(admin.TabularInline):
    model = StampEvent
    fields = ("created_at", "kind", "staff")
    readonly_fields = fields
    extra = 0
    max_num = 0
    can_delete = False
    verbose_name_plural = "Card history"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("staff")


@admin.action(description="Add one stamp to each selected card", permissions=("change",))
def add_stamp(modeladmin, request, queryset):
    rewards = sum(member.add_stamp(request.user) for member in queryset)
    count = queryset.count()
    note = f" {rewards} card{'s' if rewards != 1 else ''} completed: reward ready." if rewards else ""
    modeladmin.message_user(request, f"Added a stamp to {count} card{'s' if count != 1 else ''}.{note}", messages.SUCCESS)


@admin.register(ClubMember)
class ClubMemberAdmin(admin.ModelAdmin):
    """Find a card (type or scan its number into search), then stamp it or use a reward."""

    list_title = "Coffee Club members"
    add_title = "New Coffee Club card"
    list_intro = "Scan or type a card number in the search box to open the card, then press Add a stamp or Use reward."
    search_placeholder = "Scan or type a card number, or search by name or phone"
    add_label = "Add a card for a guest"
    list_display = ("member", "code", "progress", "rewards", "joined")
    list_display_links = ("member",)
    search_fields = ("code", "name", "email", "phone")
    search_help_text = "Type or scan the card number, or search by name, email or phone."
    list_filter = ("rewards_available",)
    actions = (add_stamp,)
    inlines = (HistoryInline,)
    readonly_fields = ("code", "stamps", "rewards_available", "rewards_redeemed", "joined_at", "customer")
    fieldsets = (
        ("Card", {"fields": ("code", "stamps", "rewards_available", "rewards_redeemed")}),
        ("Guest", {"fields": ("name", "email", "phone", "customer", "joined_at")}),
    )
    change_form_template = "admin/loyalty/clubmember/change_form.html"

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            return (("Guest", {"fields": ("name", "email", "phone")}),)
        return self.fieldsets

    def changelist_view(self, request, extra_context=None):
        # A scanned or typed card number jumps straight to that card.
        term = request.GET.get("q", "").strip().upper()
        if term.startswith("LL") and len(term) == 12:
            member = ClubMember.objects.filter(code=term).first()
            if member:
                from django.urls import reverse

                return HttpResponseRedirect(reverse("admin:loyalty_clubmember_change", args=[member.pk]))
        return super().changelist_view(request, extra_context)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        member = self.get_object(request, object_id)
        if request.method == "POST" and member and self.has_change_permission(request, member):
            action = request.POST.get("_card")
            if action == "stamp":
                earned = member.add_stamp(request.user)
                text = "Stamp added." + (" The card is full: a reward is ready to use." if earned else "")
                self.message_user(request, text, messages.SUCCESS)
                return HttpResponseRedirect(request.path)
            if action == "redeem":
                if member.redeem(request.user):
                    self.message_user(request, f"Reward used: {ClubMember.program().reward_title}.", messages.SUCCESS)
                else:
                    self.message_user(request, "This card has no reward ready.", messages.WARNING)
                return HttpResponseRedirect(request.path)
        extra = {}
        if member:
            program = ClubMember.program()
            bonus = {m.at_stamp: m.title for m in program.milestones.all()}
            extra = {
                "program": program,
                "slots": [
                    {"n": n, "filled": n <= member.stamps, "bonus": bonus.get(n), "reward": n == program.stamps_required}
                    for n in range(1, program.stamps_required + 1)
                ],
                "bonus_now": bonus.get(member.stamps) if member.stamps else None,
            }
        return super().change_view(request, object_id, form_url, {**(extra_context or {}), **extra})

    @admin.display(description="Member", ordering="name")
    def member(self, obj):
        return format_html('<span class="hv-record-primary">{}</span><span class="hv-record-secondary">{}</span>',
                           obj.name, obj.email or obj.phone or "")

    @admin.display(description="Stamps", ordering="stamps")
    def progress(self, obj):
        target = getattr(self, "_target", None) or ClubMember.program().stamps_required
        return format_html('<span class="hv-party-size">{} <span>/ {}</span></span>', obj.stamps, target)

    @admin.display(description="Rewards ready", ordering="rewards_available")
    def rewards(self, obj):
        if obj.rewards_available:
            return format_html('<span class="hv-chip hv-chip-approved">{} ready</span>', obj.rewards_available)
        return format_html('<span class="hv-chip hv-chip-muted">None</span>')

    @admin.display(description="Joined", ordering="joined_at")
    def joined(self, obj):
        return date_format(obj.joined_at, "j M Y")

    def get_changelist_instance(self, request):
        self._target = ClubMember.program().stamps_required
        return super().get_changelist_instance(request)
