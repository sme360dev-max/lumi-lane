"""The form of one Website content page, built from content/pages.py."""

import re

from django import forms
from django.core.exceptions import ValidationError
from django.utils.dateparse import parse_time

from .models import SitePhoto, SiteText
from .photos import FOCUS, focus_value, prepare, save_photo
from .pages import IMAGES
from .text import DAYS, decode, encode, week


def clean_line(value):
    """One line, single spaces; the no-break spaces of the original wording stay."""
    return re.sub(r"[^\S\xa0]+", " ", value or "").strip()


def to_clock(time):
    """07:00 → "7:00am", as the website writes it"""
    return f"{time.hour % 12 or 12}:{time.minute:02d}{'am' if time.hour < 12 else 'pm'}"


def from_clock(text):
    """"7:00am" → "07:00", for a time input"""
    match = re.fullmatch(r"(\d{1,2}):(\d{2})(am|pm)", text or "")
    if not match:
        return ""
    hour = int(match[1]) % 12 + (12 if match[3] == "pm" else 0)
    return f"{hour:02d}:{match[2]}"


def week_rows(rows):
    """The saved rows as seven days for the form: {"open", "close", "closed"}."""
    return [
        {"open": from_clock(day[0]), "close": from_clock(day[1]), "closed": False} if day else {"open": "", "close": "", "closed": True}
        for day in week(rows or [])
    ]


class HoursWidget(forms.Widget):
    """One line a day: opens, closes, or closed."""

    template_name = "content/hours.html"

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["rows"] = [{"n": n, "day": day, **row} for n, (day, row) in enumerate(zip(DAYS, value or week_rows([])))]
        return context

    def value_from_datadict(self, data, files, name):
        return [
            {"open": data.get(f"{name}-{n}-open", "").strip(), "close": data.get(f"{name}-{n}-close", "").strip(), "closed": f"{name}-{n}-closed" in data}
            for n in range(7)
        ]

    def value_omitted_from_data(self, data, files, name):
        return f"{name}-0-open" not in data


class HoursField(forms.Field):
    widget = HoursWidget

    def prepare_value(self, value):
        return week_rows(value) if value and "days" in value[0] else value

    def clean(self, value):
        """Back to the website's rows, the days that follow each other with the same hours on one row."""
        out = []
        for day, row in zip(DAYS, value or week_rows([])):
            if row["closed"]:
                out.append(None)
                continue
            opens, closes = parse_time(row["open"] or "-"), parse_time(row["close"] or "-")
            if not opens or not closes:
                raise ValidationError(f"{day}: fill in both times, or tick Closed.")
            if closes <= opens:
                raise ValidationError(f"{day}: closing time has to be after opening time.")
            out.append((to_clock(opens), to_clock(closes)))
        if not any(out):
            raise ValidationError("At least one day has to be open.")
        rows = []
        for n, hours in enumerate(out):
            if hours and n and out[n - 1] == hours:
                rows[-1]["days"] = f"{rows[-1]['days'].split(' – ')[0]} – {DAYS[n]}"
            elif hours:
                rows.append({"days": DAYS[n], "open": hours[0], "close": hours[1]})
        return rows


class TextField(forms.CharField):
    """One line of the website: checked the way the page needs it."""

    def __init__(self, spec, **kwargs):
        self.spec = spec
        super().__init__(required=False, max_length=spec["max"] or 300, **kwargs)

    def clean(self, value):
        value = clean_line(super().clean(value))
        if not value:
            return ""
        kind = self.spec["kind"]
        if kind == "handle" and not re.fullmatch(r"@[A-Za-z0-9._]{1,30}", value):
            raise ValidationError("Enter the Instagram name, like @lumilane.adl.")
        if kind == "phone" and not re.fullmatch(r"\+?[\d ()-]{6,20}", value):
            raise ValidationError("Enter a phone number, like 0405 555 442.")
        return value


def build_field(spec):
    kind = spec["kind"]
    common = {"label": spec["label"], "help_text": spec.get("help", "")}
    if kind == "hours":
        return HoursField(required=False, **common)
    if kind == "url":
        return forms.URLField(required=False, max_length=300, assume_scheme="https", widget=forms.URLInput(attrs={"class": "hv-field"}), **common)
    widget = forms.Textarea(attrs={"class": "hv-field", "rows": 4}) if kind == "long" else forms.TextInput(attrs={"class": "hv-field"})
    return TextField(spec, widget=widget, **common)


class ContentForm(forms.Form):
    """Every field starts with what the website shows. A field left empty goes back to the original line."""

    def __init__(self, page, *args, readonly=False, **kwargs):
        self.page = page
        specs = [f for section in page["sections"] for f in section["fields"]]
        slots = [slot for section in page["sections"] for slot in section["images"]]
        self.rows = {row.key: row for row in SiteText.objects.filter(key__in=[f["key"] for f in specs])}
        self.photos = {p.slot: p for p in SitePhoto.objects.filter(slot__in=slots).defer("data")}
        super().__init__(*args, **kwargs)
        for spec in specs:
            row = self.rows.get(spec["key"])
            self.fields[spec["key"]] = build_field(spec)
            self.initial[spec["key"]] = decode(spec, row.value) if row and row.value.strip() else spec["default"]
        for slot in slots:
            info, photo = IMAGES[slot], self.photos.get(slot)
            self.fields[f"photo:{slot}"] = forms.FileField(label=info["label"], required=False, widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}))
            if info.get("ratio"):
                self.fields[f"focus:{slot}"] = forms.ChoiceField(label="Keep in view", choices=FOCUS, required=False)
                self.initial[f"focus:{slot}"] = focus_value(photo)
            if slot != "og":
                self.fields[f"alt:{slot}"] = forms.CharField(label="What the photo shows", required=False, max_length=160, widget=forms.TextInput(attrs={"class": "hv-field", "placeholder": "For visitors who can't see it"}))
                self.initial[f"alt:{slot}"] = photo.alt if photo else ""
            self.fields[f"remove:{slot}"] = forms.BooleanField(label="Go back to the original picture", required=False)
        if readonly:
            for field in self.fields.values():
                field.disabled = True

    def clean(self):
        data = super().clean()
        self.prepared = {}
        for slot, info in self.slots():
            upload = data.get(f"photo:{slot}")
            if not upload:
                continue
            try:
                self.prepared[slot] = prepare(upload, cutout=bool(info.get("cutout")))
            except ValidationError as problem:
                self.add_error(f"photo:{slot}", problem)
            if f"alt:{slot}" in self.fields and not data.get(f"alt:{slot}"):
                self.add_error(f"alt:{slot}", "Say in a few words what the photo shows, for visitors who can't see it.")
        return data

    def slots(self):
        return [(slot, IMAGES[slot]) for section in self.page["sections"] for slot in section["images"]]

    def save(self):
        """Keep only what differs from the website's own copy. Returns the labels of what changed."""
        changed = []
        for section in self.page["sections"]:
            for spec in section["fields"]:
                if self._save_text(spec):
                    changed.append(f"{section['title']}: {spec['label']}")
        for slot, info in self.slots():
            data = self.cleaned_data
            if save_photo(slot, self.prepared.get(slot), data.get(f"focus:{slot}") or "50,50", clean_line(data.get(f"alt:{slot}")), data[f"remove:{slot}"]):
                changed.append(f"Photo: {info['label']}")
        return changed

    def _save_text(self, spec):
        value = encode(spec, self.cleaned_data[spec["key"]] or spec["default"])
        row = self.rows.get(spec["key"])
        if row is None:  # a new line, before `migrate` gave it its row
            row = SiteText(key=spec["key"], page=self.page["id"], label=spec["label"], default_value=encode(spec, spec["default"]))
            row.value = row.default_value
        if value == row.value:
            return False
        row.value = value
        row.save()
        return True
