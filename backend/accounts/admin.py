from django.contrib import admin, messages
from django.utils.formats import date_format
from django.utils.html import format_html

from .models import Customer, CustomerToken


@admin.action(description="Sign out of every device", permissions=("change",))
def sign_out_everywhere(modeladmin, request, queryset):
    count, _ = CustomerToken.objects.filter(customer__in=queryset).delete()
    modeladmin.message_user(request, f"Ended {count} sign-in{'s' if count != 1 else ''}.", messages.SUCCESS)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    """Guests who made an account on the website. Staff can look them up, block them or sign them out."""

    list_title = "Customer accounts"
    list_intro = "Guests who made an account on the website. Untick Active to block someone, or sign them out of every device."
    list_empty_text = "Guests who sign up on the website will show up here."
    search_placeholder = "Search by name, email, phone or card number"
    list_display = ("who", "phone", "card", "joined", "is_active")
    list_display_links = ("who",)
    list_filter = ("is_active",)
    search_fields = ("name", "email", "phone", "club_card__code")
    list_select_related = ("club_card",)
    actions = (sign_out_everywhere,)
    fields = ("name", "email", "phone", "is_active", "created_at", "last_login", "card_link")
    readonly_fields = ("created_at", "last_login", "card_link")

    def has_add_permission(self, request):
        return False  # guests sign up on the website

    @admin.display(description="Customer", ordering="name")
    def who(self, obj):
        return format_html('<span class="hv-record-primary">{}</span><span class="hv-record-secondary">{}</span>',
                           obj.name, obj.email)

    @admin.display(description="Coffee Club")
    def card(self, obj):
        card = getattr(obj, "club_card", None)
        if card is None:
            return format_html('<span class="hv-chip hv-chip-muted">No card</span>')
        return format_html('<span class="hv-chip hv-chip-approved">{}</span>', card.code)

    @admin.display(description="Joined", ordering="created_at")
    def joined(self, obj):
        return date_format(obj.created_at, "j M Y")

    @admin.display(description="Coffee Club card")
    def card_link(self, obj):
        card = getattr(obj, "club_card", None)
        if card is None:
            return "No card yet."
        from django.urls import reverse

        return format_html('<a href="{}">{} · {} stamps</a>',
                           reverse("admin:loyalty_clubmember_change", args=[card.pk]), card.code, card.stamps)
