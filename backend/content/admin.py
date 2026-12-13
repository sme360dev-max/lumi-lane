import io
import json

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.db.models import BooleanField, Count, ExpressionWrapper, Q
from django.http import Http404, HttpResponseRedirect, JsonResponse
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.formats import date_format
from django.utils.html import format_html, format_html_join
from django.views.decorators.http import require_POST

from admin_ui.tabs import QuickTabsMixin

from .forms import ContentForm, week_rows
from .models import LoyaltyMilestone, LoyaltyProgram, NewsPost, Publish, SitePhoto, SiteText, money
from .pages import IMAGES, PAGES, page_fields
from .pages import page as find_page
from .publish import can_publish, has_local_website, publish, refresh_local, request_rebuild, website_state

MAX_UPLOAD = 8 * 1024 * 1024
COVER_MAX = (1600, 1600)


def website_url(path=""):
    return f"{settings.PUBLIC_WEBSITE_URL}{path}" if settings.PUBLIC_WEBSITE_URL else ""


class PublishOnSaveMixin:
    """News and the loyalty programme: the website loads them live. Saving also asks for a build, for search engines."""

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
            request_rebuild()
            messages.info(request, "It shows on the website within a minute.")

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


# --- Website content -------------------------------------------------------------------------


def _original(spec):
    """The website's own line, to read."""
    if spec["kind"] == "hours":
        return ", ".join(f"{row['days']} {row['open']} to {row['close']}" for row in spec["default"])
    return spec["default"]


def _sections(page, form):
    """The form's fields in the order of the page, with what the template needs beside each one."""
    out = []
    for section in page["sections"]:
        lines = []
        for spec in section["fields"]:
            row = form.rows.get(spec["key"])
            lines.append({
                "field": form[spec["key"]],
                "kind": spec["kind"],
                "original": _original(spec) if row and row.is_changed else "",
                # what "Use the original" puts in the field (static/content/website-content.js)
                "restore": json.dumps(week_rows(spec["default"])) if spec["kind"] == "hours" else spec["default"],
            })
        pictures = []
        for slot in section["images"]:
            info, photo, ratio = IMAGES[slot], form.photos.get(slot), IMAGES[slot].get("ratio")
            upload = form[f"photo:{slot}"]
            alt = form[f"alt:{slot}"] if f"alt:{slot}" in form.fields else None
            wrong = bool(upload.errors or alt and alt.errors)
            pictures.append({
                "info": info,
                "photo": photo,
                "src": reverse("content-photo", args=[photo.digest]) if photo else website_url(info["current"]),
                "ratio": f"{ratio[0]} / {ratio[1]}" if ratio else "",
                "focus_css": f"{photo.focus_x}% {photo.focus_y}%" if photo else "50% 50%",
                "upload": upload,
                "focus": form[f"focus:{slot}"] if ratio else None,
                "alt": alt,
                "remove": form[f"remove:{slot}"] if photo else None,
                "wrong": wrong,
                "open": photo or wrong,
            })
        out.append({
            "title": section["title"], "note": section["note"], "lines": lines, "pictures": pictures,
            "wrong": any(line["field"].errors for line in lines) or any(p["wrong"] for p in pictures),
        })
    return out


def _tabs(current):
    """Every page of the website, with how many of its lines and photos differ from the original."""
    changed = {row.key for row in SiteText.objects.all() if row.is_changed and row.value.strip()}
    uploaded = set(SitePhoto.objects.values_list("slot", flat=True))
    return [
        {
            "label": p["label"],
            "url": reverse("admin:content_page", args=[p["id"]]),
            "current": p["id"] == current["id"],
            "changed": sum(f["key"] in changed for f in page_fields(p)) + sum(slot in uploaded for s in p["sections"] for slot in s["images"]),
        }
        for p in PAGES
    ]


@admin.register(SiteText)
class WebsiteContentAdmin(admin.ModelAdmin):
    """Not a table: one screen for each page of the website (templates/content/page.html).

    Saving keeps a change here; Publish builds the website with everything that is saved."""

    def get_urls(self):
        view = self.admin_site.admin_view
        return [
            path("", view(self.changelist_view), name="content_sitetext_changelist"),
            path("publish/", view(self.publish_view), name="content_publish"),
            path("state/", view(self.state_view), name="content_state"),
            path("<slug:page_id>/", view(self.page_view), name="content_page"),
        ]

    def has_add_permission(self, request):
        return False  # the lines come from the website's code

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        if not self.has_view_permission(request):
            raise PermissionDenied
        return redirect("admin:content_page", PAGES[0]["id"])

    def page_view(self, request, page_id):
        can_change = self.has_change_permission(request)
        if not self.has_view_permission(request) or request.method == "POST" and not can_change:
            raise PermissionDenied
        page = find_page(page_id)
        if page is None:
            raise Http404
        form = ContentForm(page, request.POST or None, request.FILES or None, readonly=not can_change)
        if request.method == "POST":
            if form.is_valid():
                changed = form.save()
                if changed:
                    LogEntry.objects.create(
                        user=request.user, content_type=ContentType.objects.get_for_model(SiteText), action_flag=CHANGE,
                        object_repr=f"Website content: {page['label']}", change_message=f"Changed {', '.join(changed)}.",
                    )
                if "_publish" in request.POST:
                    return self._publish(request, page_id)
                if changed:
                    messages.success(request, "Saved. Press Publish when you want it on the website." if can_publish() else "Saved.")
                else:
                    messages.info(request, "Nothing was changed.")
                # also when nothing changed: Save is how to try again
                if has_local_website() and not refresh_local():
                    messages.warning(request, "The website on this computer was not updated. Run npm run content:pull in website/ to see why.")
                return redirect("admin:content_page", page_id)
            messages.error(request, "Not saved yet: check the lines marked in red. Photos have to be chosen again.")
        link = page.get("link")
        return TemplateResponse(request, "content/page.html", {
            **self.admin_site.each_context(request),
            "title": f"Website content: {page['label']}",
            "opts": self.model._meta,
            "page": page,
            "page_link": {"label": link["label"], "url": reverse(link["url"])} if link and request.user.has_perm(link["perm"]) else None,
            "tabs": _tabs(page),
            "form": form,
            "sections": _sections(page, form),
            "can_change": can_change,
            "can_publish": can_change and can_publish(),
            "last_publish": Publish.objects.select_related("user").first(),
            "page_url": website_url(page["path"]),
            "local": has_local_website(),
        })

    @method_decorator(require_POST)
    def publish_view(self, request):
        if not self.has_change_permission(request):
            raise PermissionDenied
        page_id = request.POST.get("page", "")
        return self._publish(request, page_id if find_page(page_id) else PAGES[0]["id"])

    def _publish(self, request, page_id):
        if not can_publish():
            messages.warning(request, "Saved, but publishing is not set up on this server yet (WEBSITE_DEPLOY_HOOK_URL).")
        elif publish(request.user):
            messages.success(request, "Publishing. The website shows it in a few minutes.")
        else:
            messages.error(request, "Your changes are saved, but the website's host did not answer. Press Publish again in a minute.")
        return redirect("admin:content_page", page_id)

    def state_view(self, request):
        if not self.has_view_permission(request):
            raise PermissionDenied
        response = JsonResponse({"state": website_state()})
        response["Cache-Control"] = "no-store"
        return response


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
