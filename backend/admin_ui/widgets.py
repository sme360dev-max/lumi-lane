"""
The phone's or browser's own date and time pickers in every admin form.

Django's admin draws dates as plain text boxes ("01/12/2026") with a small
calendar icon, "Today" / "Now" links and a note about the server's time zone.
Staff found that fiddly. A native <input type="date"> opens the picker people
already know from their phone, and the date in words is spelled out under it
(admin.js, .hv-date-echo-source) so 04/05 can never be read two ways.
"""

from django import forms
from django.utils.timezone import localtime, is_aware


class NativeDateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, attrs=None, format=None):
        attrs = {"class": "hv-native-date hv-date-echo-source", **(attrs or {})}
        super().__init__(attrs=attrs, format="%Y-%m-%d")


class NativeTimeInput(forms.TimeInput):
    input_type = "time"

    def __init__(self, attrs=None, format=None):
        attrs = {"class": "hv-native-time", "step": 60, **(attrs or {})}
        super().__init__(attrs=attrs, format="%H:%M")


class NativeSplitDateTime(forms.MultiWidget):
    """A date box and a time box side by side, for a DateTimeField."""

    supports_microseconds = False
    template_name = "admin_ui/widgets/split_datetime.html"

    def __init__(self, attrs=None):
        super().__init__((NativeDateInput(attrs), NativeTimeInput(attrs)))

    def decompress(self, value):
        if value:
            if is_aware(value):
                value = localtime(value)
            return [value.date(), value.time().replace(microsecond=0)]
        return [None, None]


def install():
    """
    Make these the admin's defaults for every date, time and date-time field.

    Called from AdminUiConfig.ready(), which runs before django.contrib.admin
    registers the ModelAdmins (admin_ui is listed first in INSTALLED_APPS), and
    each ModelAdmin copies these defaults when it is registered.
    """
    from django.contrib.admin import options
    from django.db import models

    options.FORMFIELD_FOR_DBFIELD_DEFAULTS[models.DateField] = {"widget": NativeDateInput}
    options.FORMFIELD_FOR_DBFIELD_DEFAULTS[models.TimeField] = {"widget": NativeTimeInput}
    options.FORMFIELD_FOR_DBFIELD_DEFAULTS[models.DateTimeField] = {
        "form_class": forms.SplitDateTimeField,
        "widget": NativeSplitDateTime,
    }
