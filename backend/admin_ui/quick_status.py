"""
One button per row for the next step of a record (Confirm a booking, mark an
order Ready), so the everyday job is one click from the list instead of
open → find the button → back to the list.

The button lives inside the list's own form (which already carries the CSRF
token) and posts to a small view of its own with `formaction`, so no nested
forms and no JavaScript are needed.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseNotAllowed, HttpResponseRedirect
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.http import url_has_allowed_host_and_scheme

from admin_ui.templatetags.admin_ui import icon


class QuickStatusMixin:
    """
    Set `quick_steps` to {current status: (next status, button label, "is-go" or "")}
    and add "next_step" to list_display. Statuses with no entry show no button.
    """

    quick_steps = {}
    quick_status_field = "status"

    def get_urls(self):
        info = self.opts.app_label, self.opts.model_name
        mine = [
            path(
                "<path:object_id>/next-step/",
                self.admin_site.admin_view(self.quick_status_view),
                name="%s_%s_next_step" % info,
            )
        ]
        return mine + super().get_urls()

    def get_list_display(self, request):
        shown = super().get_list_display(request)
        if not self.has_change_permission(request):
            shown = tuple(name for name in shown if name != "next_step")
        return shown

    def quick_status_message(self, obj):
        return f"{obj}: {obj.get_status_display().lower()}."

    def quick_status_view(self, request, object_id):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        obj = self.get_object(request, object_id)
        if obj is None or not self.has_change_permission(request, obj):
            raise PermissionDenied
        wanted = request.POST.get("_next_step", "")
        step = self.quick_steps.get(getattr(obj, self.quick_status_field))
        if step and str(step[0]) == wanted:
            setattr(obj, self.quick_status_field, step[0])
            obj.save()
            self.log_change(request, obj, [{"changed": {"fields": [self.quick_status_field]}}])
            self.message_user(request, self.quick_status_message(obj), messages.SUCCESS)
        else:
            # Someone else moved it on in the meantime; say so, change nothing.
            self.message_user(request, f"{obj} was already updated. Nothing was changed.", messages.WARNING)
        back = request.META.get("HTTP_REFERER", "")
        if not url_has_allowed_host_and_scheme(back, {request.get_host()}, request.is_secure()):
            back = reverse("admin:%s_%s_changelist" % (self.opts.app_label, self.opts.model_name))
        return HttpResponseRedirect(back)

    def next_step(self, obj):
        step = self.quick_steps.get(getattr(obj, self.quick_status_field))
        if not step:
            return format_html('<span class="hv-row-done">—</span>')
        status, label, css = step
        url = reverse("admin:%s_%s_next_step" % (self.opts.app_label, self.opts.model_name), args=[obj.pk])
        return format_html(
            '<button type="submit" form="changelist-form" formaction="{}" formmethod="post" '
            'name="_next_step" value="{}" class="hv-row-btn {}">{}{}</button>',
            url, status, css, icon("check" if css == "is-go" else "arrow-right"), label,
        )

    next_step.short_description = "Next step"
