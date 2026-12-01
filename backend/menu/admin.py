from functools import partial

from django import forms
from django.contrib import admin
from django.db import models
from django.db.models import Count
from django.forms import modelformset_factory

from admin_ui.tabs import QuickTabsMixin

from .models import MenuCategory, MenuItem, MenuSection, PriceOption

SHORT_TEXT = {models.TextField: {"widget": forms.Textarea(attrs={"rows": 2, "cols": 52})}}


class SectionInline(admin.TabularInline):
    model = MenuSection
    fields = ("title", "kind", "order", "is_active")
    extra = 0
    show_change_link = True


@admin.register(MenuCategory)
class MenuCategoryAdmin(admin.ModelAdmin):
    list_title = "Menu tabs"
    list_intro = "The tabs across the top of the website's menu page (Brunch, Coffee & Drinks…). You rarely need to change these."
    list_display = ("name", "slug", "price_style", "section_count", "order", "is_active")
    list_editable = ("order", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    fields = ("name", "slug", "price_style", "order", "is_active")
    inlines = (SectionInline,)

    @admin.display(description="Sections", ordering="_sections")
    def section_count(self, obj):
        return obj._sections

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_sections=Count("sections"))


class ItemInline(admin.TabularInline):
    model = MenuItem
    extra = 1
    formfield_overrides = SHORT_TEXT


class StandardItemInline(ItemInline):
    fields = ("name", "description", "price", "order", "is_available")


class AcaiItemInline(ItemInline):
    fields = ("name", "description", "order", "is_available")


class WineItemInline(ItemInline):
    fields = ("name", "region", "glass_price", "bottle_price", "order", "is_available")


class PriceOptionInline(admin.TabularInline):
    model = PriceOption
    fields = ("group", "label", "price", "order")
    extra = 1


# Each section type edits only the columns the website shows for it.
INLINES_BY_KIND = {
    MenuSection.Kind.STANDARD: (StandardItemInline,),
    MenuSection.Kind.ACAI: (AcaiItemInline,),
    MenuSection.Kind.WINE: (WineItemInline,),
    MenuSection.Kind.PRICING: (PriceOptionInline,),
}


@admin.register(MenuSection)
class MenuSectionAdmin(admin.ModelAdmin):
    list_title = "Menu sections"
    list_intro = "The headings inside each menu tab, such as “All Day” or “Smoothies”. Untick Active to hide a whole section."
    search_placeholder = "Search sections"
    list_display = ("section_title", "category", "kind", "item_count", "order", "is_active")
    list_display_links = ("section_title",)
    list_editable = ("order", "is_active")
    list_filter = ("category", "kind", "is_active")
    list_select_related = ("category",)
    search_fields = ("title", "note")
    fields = ("category", "kind", "title", "note", "order", "is_active")
    formfield_overrides = SHORT_TEXT
    list_per_page = 100

    @admin.display(description="Section", ordering="title")
    def section_title(self, obj):
        return obj.title or obj.get_kind_display()

    @admin.display(description="Items", ordering="_items")
    def item_count(self, obj):
        return obj._items

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_items=Count("items"))

    def get_inlines(self, request, obj):
        # A new section is saved first, then its items appear for its type.
        return INLINES_BY_KIND.get(obj.kind, ()) if obj else ()


@admin.register(MenuItem)
class MenuItemAdmin(QuickTabsMixin, admin.ModelAdmin):
    """The everyday screen: find an item and change its price or availability right in the list.

    Tabs across the top jump between menu tabs; glass and bottle columns only show where wine is.
    """

    list_display = ("name", "section", "price", "glass_price", "bottle_price", "is_available")
    list_editable = ("price", "glass_price", "bottle_price", "is_available")
    list_filter = ("section", "is_available")
    list_select_related = ("section__category",)
    search_fields = ("name", "description", "region")
    list_per_page = 50
    quick_tab_param = "section__category__id__exact"
    list_title = "Menu items & prices"
    add_title = "New menu item"
    list_intro = (
        "Change a price or untick Available to mark an item sold out, then press Save at the bottom. "
        "The website updates within about a minute."
    )
    search_placeholder = "Search for a dish or drink"
    add_label = "Add menu item"
    formfield_overrides = {models.TextField: {"widget": forms.Textarea(attrs={"rows": 3, "cols": 60})}}
    readonly_fields = ("updated_at",)

    def get_quick_tabs(self, request):
        counts = dict(MenuItem.objects.values_list("section__category").annotate(n=Count("id")))
        return [(c.pk, c.name, counts.get(c.pk, 0)) for c in MenuCategory.objects.all()]

    def get_list_display(self, request):
        category = request.GET.get(self.quick_tab_param)
        sections = MenuSection.objects.filter(category_id=category) if category and category.isdigit() else None
        if sections is None:
            return self.list_display
        kinds = set(sections.values_list("kind", flat=True))
        columns = ["name", "section"]
        if kinds - {MenuSection.Kind.WINE, MenuSection.Kind.ACAI}:
            columns.append("price")
        if MenuSection.Kind.WINE in kinds:
            columns += ["glass_price", "bottle_price"]
        return (*columns, "is_available")

    def get_list_editable(self, request):
        shown = set(self.get_list_display(request))
        return tuple(f for f in self.list_editable if f in shown)

    # Only the price columns on screen are editable, so a hidden column is never posted back blank.
    # (Both methods below mirror Django's own, with the per-request list instead of self.list_editable.)
    def get_changelist_instance(self, request):
        list_display = self.get_list_display(request)
        list_display_links = self.get_list_display_links(request, list_display)
        if self.get_actions(request):
            list_display = ["action_checkbox", *list_display]
        ChangeList = self.get_changelist(request)
        return ChangeList(
            request, self.model, list_display, list_display_links, self.get_list_filter(request),
            self.date_hierarchy, self.get_search_fields(request), self.get_list_select_related(request),
            self.list_per_page, self.list_max_show_all, self.get_list_editable(request), self,
            self.get_sortable_by(request), self.search_help_text,
        )

    def get_changelist_formset(self, request, **kwargs):
        defaults = {"formfield_callback": partial(self.formfield_for_dbfield, request=request), **kwargs}
        return modelformset_factory(
            self.model, self.get_changelist_form(request), extra=0, fields=self.get_list_editable(request), **defaults
        )

    def get_fieldsets(self, request, obj=None):
        return (
            (None, {"fields": ("section", "name", "description")}),
            ("Price", {"fields": ("price", ("glass_price", "bottle_price"), "region")}),
            ("Display", {"fields": ("is_available", "order", "slug", "updated_at")}),
        )
