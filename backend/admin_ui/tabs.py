"""Quick tabs above a changelist: one click per page, menu tab or post type instead of a dropdown."""

from django.contrib.admin.views.main import PAGE_VAR


class QuickTabsMixin:
    """Set quick_tab_param (a list lookup such as "page__exact") and get_quick_tabs()."""

    change_list_template = "admin_ui/change_list_tabs.html"
    quick_tab_param = None
    quick_tab_all_label = "All"

    def get_quick_tabs(self, request):
        """[(value, label, count or None)] in display order."""
        return []

    def lookup_allowed(self, lookup, value, request=None):
        if lookup == self.quick_tab_param:
            return True
        return super().lookup_allowed(lookup, value, request)

    def quick_tabs(self, request):
        param = self.quick_tab_param
        current = request.GET.get(param)
        base = request.GET.copy()
        for key in (param, PAGE_VAR):
            base.pop(key, None)
        tabs = []
        if self.quick_tab_all_label:
            tabs.append({"label": self.quick_tab_all_label, "url": "?" + base.urlencode(), "active": current is None, "count": None})
        for value, label, count in self.get_quick_tabs(request):
            query = base.copy()
            query[param] = str(value)
            tabs.append({"label": label, "url": "?" + query.urlencode(), "active": current == str(value), "count": count})
        return tabs

    def changelist_view(self, request, extra_context=None):
        extra_context = {**(extra_context or {}), "quick_tabs": self.quick_tabs(request)}
        return super().changelist_view(request, extra_context)
