import io

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import BooleanField, Count, ExpressionWrapper, Q
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import path, reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html, format_html_join

from admin_ui.tabs import QuickTabsMixin

from .defaults import PAGES
from .models import LoyaltyMilestone, LoyaltyProgram, NewsPost, SiteText, money
from .publish import OFF, request_rebuild, rebuild_message

MAX_UPLOAD = 8 * 1024 * 1024
COVER_MAX = (1600, 1600)


def website_url(path=""):
    return f"{settings.PUBLIC_WEBSITE_URL}{path}" if settings.PUBLIC_WEBSITE_URL else ""


class PublishOnSaveMixin:
    """After any save or delete, ask the website to rebuild and say what happens next, once per request."""

    shows_live = False  # True when the website also loads this live (news, rewards)

    def _changed(self, request):
        request._website_changed = True

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        self._changed(request)

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        self._changed(request)

    def delete_queryset(self, request, queryset):
        super().delete_queryset(request, queryset)
        self._changed(request)

    def _announce(self, request):
        if getattr(request, "_website_changed", False) and not getattr(request, "_website_announced", False):
            request._website_announced = True
            messages.info(request, rebuild_message(request_rebuild(), live=self.shows_live))

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, extra_context)
        self._announce(request)
        return response

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        response = super().changeform_view(request, object_id, form_url, extra_context)
        self._announce(request)
        return response

    def delete_view(self, request, object_id, extra_context=None):
        response = super().delete_view(request, object_id, extra_context)
        self._announce(request)
        return response


# --- Page text --------------------------------------------------------------------------------


class SiteTextListForm(forms.ModelForm):
    class Meta:
        model = SiteText
        fields = ("value",)
        widgets = {"value": forms.Textarea(attrs={"rows": 1, "data-hv-autogrow": "", "class": "hv-text-cell"})}


@admin.action(description="Put back the original text", permissions=("change",))
def reset_to_original(modeladmin, request, queryset):
    changed = 0
    for row in queryset:
        if row.is_changed:
            row.value = row.default_value
            row.save(update_fields=("value", "updated_at"))
            changed += 1
    if changed:
        request._website_changed = True
    modeladmin.message_user(request, f"Put back the original text for {changed} item{'s' if changed != 1 else ''}.")


@admin.register(SiteText)
class SiteTextAdmin(PublishOnSaveMixin, QuickTabsMixin, admin.ModelAdmin):
    list_title = "Page text"
    list_intro = "The words on each page of the website. Pick a page, change the text and press Save. A blank box goes back to the original words."
    search_placeholder = "Search for a word on the website"
    list_display = ("where", "value", "state")
    list_display_links = ("where",)
    list_editable = ("value",)
    search_fields = ("label", "value", "key")
    list_per_page = 100
    actions = (reset_to_original,)
    quick_tab_param = "page__exact"
    quick_tab_all_label = None
    readonly_fields = ("page", "label", "original")
    fields = ("page", "label", "value", "original")

    def get_quick_tabs(self, request):
        counts = dict(SiteText.objects.values_list("page").annotate(n=Count("id")))
        return [(value, label, counts.get(value, 0)) for value, label in PAGES if counts.get(value)]

    def changelist_view(self, request, extra_context=None):
        # Open on the first page rather than a 70-row list of everything.
        if "page__exact" not in request.GET and not request.GET.get("q") and request.method == "GET":
            params = request.GET.copy()
            params["page__exact"] = PAGES[0][0]
            return HttpResponseRedirect(f"{request.path}?{params.urlencode()}")
        extra = {"extra_tools": self.extra_tools(request)}
        return super().changelist_view(request, {**(extra_context or {}), **extra})

    def extra_tools(self, request):
        tools = []
        if self.has_change_permission(request) and settings.WEBSITE_DEPLOY_HOOK_URL:
            tools.append({"label": "Update website now", "url": reverse("admin:content_sitetext_publish"), "post": True})
        if settings.PUBLIC_WEBSITE_URL:
            tools.append({"label": "Open website", "url": website_url("/"), "external": True})
        return tools

    def get_changelist_form(self, request, **kwargs):
        return SiteTextListForm

    def get_urls(self):
        return [
            path("publish/", self.admin_site.admin_view(self.publish_view), name="content_sitetext_publish"),
            *super().get_urls(),
        ]

    def publish_view(self, request):
        if request.method != "POST":
            return redirect("admin:content_sitetext_changelist")
        if not self.has_change_permission(request):
            raise PermissionDenied
        status = request_rebuild(force=True)
        if status == OFF:
            messages.warning(request, "No website deploy hook is set up, so the website cannot be rebuilt from here.")
        else:
            messages.success(request, "The website is rebuilding. Changes show in a couple of minutes.")
        return redirect(request.META.get("HTTP_REFERER") or reverse("admin:content_sitetext_changelist"))

    def has_add_permission(self, request):
        return False  # the rows come from the website's code

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Where it shows", ordering="order")
    def where(self, obj):
        if not obj.help_text:
            return format_html('<span class="hv-record-primary">{}</span>', obj.label)
        return format_html('<span class="hv-record-primary">{}</span><span class="hv-record-secondary">{}</span>',
                           obj.label, obj.help_text)

    @admin.display(description="")
    def state(self, obj):
        if obj.is_changed:
            return format_html('<span class="hv-chip hv-chip-approved" title="Original: {}">Edited</span>', obj.default_value)
        return format_html('<span class="hv-chip hv-chip-muted">Original</span>')

    @admin.display(description="Original text")
    def original(self, obj):
        return obj.default_value

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        field = form.base_fields["value"]
        if obj and obj.multiline:
            field.widget = forms.Textarea(attrs={"rows": 8, "cols": 80})
        else:
            field.widget = forms.TextInput(attrs={"size": 80})
        field.help_text = (obj.help_text if obj else "") or "Leave blank to use the original text."
        return form


# --- News ------------------------------------------------------------------------------------


class NewsPostForm(forms.ModelForm):
    cover_file = forms.ImageField(
        label="Upload a photo", required=False,
        help_text="JPG, PNG or WebP up to 8 MB. Landscape works best; it is resized for the web.",
    )
    remove_cover = forms.BooleanField(label="Remove the current photo", required=False)

    class Meta:
        model = NewsPost
        fields = "__all__"
        widgets = {
            "excerpt": forms.Textarea(attrs={"rows": 2, "cols": 80}),
            "body": forms.Textarea(attrs={"rows": 12, "cols": 80}),
        }

    def clean_cover_file(self):
        upload = self.cleaned_data.get("cover_file")
        if upload and upload.size > MAX_UPLOAD:
            raise forms.ValidationError("That photo is larger than 8 MB. Pick a smaller one.")
        return upload

    def save(self, commit=True):
        post = super().save(commit=False)
        upload = self.cleaned_data.get("cover_file")
        if upload:
            post.cover = _to_webp(upload)
        elif self.cleaned_data.get("remove_cover"):
            post.cover = None
        if commit:
            post.save()
        return post


def _to_webp(upload):
    from PIL import Image, ImageOps

    upload.seek(0)
    with Image.open(upload) as image:
        image = ImageOps.exif_transpose(image)
        image.thumbnail(COVER_MAX)
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
        out = io.BytesIO()
        image.save(out, "WEBP", quality=82, method=5)
    return out.getvalue()


@admin.action(description="Publish selected posts", permissions=("change",))
def publish_posts(modeladmin, request, queryset):
    count = queryset.update(is_published=True, updated_at=timezone.now())
    request._website_changed = True
    modeladmin.message_user(request, f"Published {count} post{'s' if count != 1 else ''}.")


@admin.action(description="Hide selected posts", permissions=("change",))
def hide_posts(modeladmin, request, queryset):
    count = queryset.update(is_published=False, updated_at=timezone.now())
    request._website_changed = True
    modeladmin.message_user(request, f"Hid {count} post{'s' if count != 1 else ''}.")


@admin.register(NewsPost)
class NewsPostAdmin(PublishOnSaveMixin, QuickTabsMixin, admin.ModelAdmin):
    form = NewsPostForm
    shows_live = True
    list_title = "News & stories"
    add_title = "Write a post"
    list_intro = "Posts on the website's News page: a new dish, an event, an offer or press coverage."
    search_placeholder = "Search posts"
    add_label = "Write a post"
    list_display = ("post_card", "kind_chip", "date_cell", "status_chip", "is_pinned")
    list_display_links = ("post_card",)
    list_editable = ("is_pinned",)
    list_filter = ("is_published",)
    search_fields = ("title", "excerpt", "body")
    actions = (publish_posts, hide_posts)
    quick_tab_param = "kind__exact"
    readonly_fields = ("cover_preview", "updated_at")
    fieldsets = (
        (None, {"fields": ("title", "kind", "excerpt", "body")}),
        ("Photo", {"fields": ("cover_preview", "cover_file", "remove_cover", "cover_alt")}),
        ("Link", {"fields": ("link_url", "link_label"), "description": "For press coverage, an event page or a post."}),
        ("Publishing", {"fields": ("is_published", "is_pinned", "published_at", "slug", "updated_at")}),
    )

    def get_queryset(self, request):
        # The list shows a small photo, so it needs to know which posts have one, not the bytes.
        return super().get_queryset(request).defer("cover").annotate(
            _has_cover=ExpressionWrapper(Q(cover__isnull=False), output_field=BooleanField())
        )

    def get_quick_tabs(self, request):
        counts = dict(NewsPost.objects.values_list("kind").annotate(n=Count("id")))
        return [(value, label, counts.get(value, 0)) for value, label in NewsPost.Kind.choices]

    def changelist_view(self, request, extra_context=None):
        tools = []
        if settings.PUBLIC_WEBSITE_URL:
            tools.append({"label": "See the News page", "url": website_url("/news/"), "external": True})
        return super().changelist_view(request, {**(extra_context or {}), "extra_tools": tools})

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            # Nothing to preview or remove on a new post.
            fieldsets = list(self.fieldsets)
            fieldsets[1] = ("Photo", {"fields": ("cover_file", "cover_alt")})
            fieldsets[3] = ("Publishing", {"fields": ("is_published", "is_pinned", "published_at", "slug")})
            return fieldsets
        return self.fieldsets

    def view_on_site(self, obj):
        return website_url(f"/news/#{obj.slug}") or None

    def _cover_url(self, obj):
        return reverse("news-cover", args=[obj.slug]) + f"?v={int(obj.updated_at.timestamp())}"

    @admin.display(description="Post", ordering="title")
    def post_card(self, obj):
        thumb = (
            format_html('<img class="hv-news-thumb" src="{}" alt="" loading="lazy">', self._cover_url(obj))
            if getattr(obj, "_has_cover", False)
            else format_html('<span class="hv-news-thumb hv-news-thumb-empty" aria-hidden="true"></span>')
        )
        return format_html(
            '<span class="hv-news-row">{}<span><span class="hv-record-primary">{}</span>'
            '<span class="hv-record-secondary">{}</span></span></span>',
            thumb, obj.title, (obj.excerpt or obj.body)[:110],
        )

    @admin.display(description="Type", ordering="kind")
    def kind_chip(self, obj):
        return format_html('<span class="hv-chip hv-chip-muted">{}</span>', obj.get_kind_display())

    @admin.display(description="Date", ordering="published_at")
    def date_cell(self, obj):
        return date_format(timezone.localtime(obj.published_at), "j M Y")

    @admin.display(description="On website", ordering="is_published")
    def status_chip(self, obj):
        if not obj.is_published:
            return format_html('<span class="hv-chip hv-chip-rejected">Hidden</span>')
        if obj.published_at > timezone.now():
            return format_html('<span class="hv-chip hv-chip-pending">Scheduled</span>')
        return format_html('<span class="hv-chip hv-chip-approved">Live</span>')

    @admin.display(description="Current photo")
    def cover_preview(self, obj):
        if not obj or not obj.has_cover:
            return "No photo yet."
        return format_html('<img class="hv-news-cover" src="{}" alt="">', self._cover_url(obj))


# --- Loyalty ----------------------------------------------------------------------------------


class MilestoneInline(admin.TabularInline):
    model = LoyaltyMilestone
    extra = 0
    fields = ("at_stamp", "title", "value")
    verbose_name = "Bonus reward"
    verbose_name_plural = "Bonus rewards along the card (optional)"


class LoyaltyForm(forms.ModelForm):
    class Meta:
        model = LoyaltyProgram
        fields = "__all__"
        widgets = {
            "stamps_required": forms.NumberInput(attrs={"min": 2, "max": 30, "data-hv-stamp-count": ""}),
            "how_it_works": forms.Textarea(attrs={"rows": 5, "cols": 80}),
            "terms": forms.Textarea(attrs={"rows": 6, "cols": 80}),
        }


@admin.register(LoyaltyProgram)
class LoyaltyProgramAdmin(PublishOnSaveMixin, admin.ModelAdmin):
    """One programme, so the list jumps straight to its form."""

    form = LoyaltyForm
    shows_live = True
    inlines = (MilestoneInline,)
    readonly_fields = ("card_preview", "updated_at")
    fieldsets = (
        (None, {"fields": ("is_active", "name", "card_preview")}),
        ("The card", {"fields": ("stamps_required", "stamp_rule", "min_spend", "expiry_days")}),
        ("Reward for a full card", {"fields": ("reward_title", "reward_value")}),
        ("On the Coffee Club page", {"fields": ("how_it_works", "terms", "updated_at")}),
    )

    def changelist_view(self, request, extra_context=None):
        program = LoyaltyProgram.load()
        return redirect("admin:content_loyaltyprogram_change", program.pk)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return super().change_view(request, object_id, form_url, {**(extra_context or {}), "title": "Loyalty programme"})

    def view_on_site(self, obj):
        return website_url("/loyalty/#club-programme") or None

    def response_change(self, request, obj):
        # Stay on the one form there is instead of bouncing to a list of one.
        if "_continue" not in request.POST and "_addanother" not in request.POST:
            self.message_user(request, "The loyalty programme was saved.", messages.SUCCESS)
            return HttpResponseRedirect(request.path)
        return super().response_change(request, obj)

    @admin.display(description="Card preview")
    def card_preview(self, obj):
        bonus = {m.at_stamp: m for m in obj.milestones.all()} if obj.pk else {}
        cells = []
        for n in range(1, obj.stamps_required + 1):
            if n == obj.stamps_required:
                cells.append(("hv-stamp hv-stamp-reward", "★", obj.reward_title))
            elif n in bonus:
                cells.append(("hv-stamp hv-stamp-bonus", str(n), bonus[n].title))
            else:
                cells.append(("hv-stamp", str(n), f"Stamp {n}"))
        reward = obj.reward_title + (f" · up to {money(obj.reward_value)}" if obj.reward_value is not None else "")
        return format_html(
            '<div class="hv-stampcard{}"><div class="hv-stampcard-head"><strong>{}</strong><span>{}</span></div>'
            '<ol class="hv-stamps">{}</ol><p class="hv-stampcard-foot">{} stamps → {}</p></div>',
            "" if obj.is_active else " is-paused",
            obj.name,
            "Running" if obj.is_active else "Paused",
            format_html_join("", '<li class="{}" title="{}"><span>{}</span></li>', ((c, t, label) for c, label, t in cells)),
            obj.stamps_required,
            reward,
        )
