"""What the website shows now: the saved lines, the opening hours and the photos, and their version."""

import hashlib
import json
from datetime import datetime

from django.urls import reverse

from .models import SitePhoto, SiteText
from .pages import HOURS_KEY, IMAGES, fields

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def encode(field, value):
    """A line as the database keeps it (always text)."""
    return json.dumps(value, ensure_ascii=False) if field["kind"] == "hours" else value


def decode(field, stored):
    if field["kind"] != "hours":
        return stored
    try:
        return json.loads(stored)
    except ValueError:
        return field["default"]


def site_text():
    """key → text for the website, the hours apart; a blank line is left out, so the website keeps its own."""
    known = fields()
    return {
        key: value for key, value in SiteText.objects.values_list("key", "value")
        if key in known and key != HOURS_KEY and value.strip()
    }


def week(rows):
    """Rows such as {"days": "Monday – Friday", "open": "7:00am", "close": "4:00pm"} as seven (open, close) or None."""
    out = [None] * 7
    for row in rows:
        first, _, last = row["days"].partition(" – ")
        start = DAYS.index(first)
        for n in range((DAYS.index(last or first) - start) % 7 + 1):
            out[(start + n) % 7] = (row["open"], row["close"])
    return out


def _time(text):
    return datetime.strptime(text, "%I:%M%p").time()


def opening_week():
    """Monday to Sunday as (opens, closes), or None when closed. Pickup orders are checked against it."""
    field = fields()[HOURS_KEY]
    stored = SiteText.objects.filter(key=HOURS_KEY).values_list("value", flat=True).first()
    rows = decode(field, stored) if stored else field["default"]
    return [(_time(day[0]), _time(day[1])) if day else None for day in week(rows)]


def opening_hours():
    """The days that share the same hours, for the website: {"days": [...], "opens": "07:00", "closes": "16:00"}."""
    rows = []
    for name, day in zip(DAYS, opening_week()):
        hours = day and {"opens": f"{day[0]:%H:%M}", "closes": f"{day[1]:%H:%M}"}
        if hours and rows and rows[-1]["next"] == name and rows[-1]["hours"] == hours:
            rows[-1]["days"].append(name)
        elif hours:
            rows.append({"days": [name], "hours": hours})
        if hours:
            rows[-1]["next"] = DAYS[(DAYS.index(name) + 1) % 7]
    return [{"days": row["days"], **row["hours"]} for row in rows]


def site_photos():
    """slot → where the website's build downloads the photo, and how to crop it."""
    return {
        photo.slot: {
            "url": reverse("content-photo", args=[photo.digest]), "hash": photo.digest,
            "focus": [photo.focus_x / 100, photo.focus_y / 100], "alt": photo.alt,
        }
        for photo in SitePhoto.objects.defer("data") if photo.slot in IMAGES
    }


def content_version():
    """Changes with every saved change, and is "" while the website shows only its originals."""
    known = fields()
    text = {
        key: value for key, value, default in SiteText.objects.values_list("key", "value", "default_value")
        if key in known and value.strip() and value != default
    }
    photos = site_photos()
    if not text and not photos:
        return ""
    return hashlib.sha256(json.dumps([text, photos], sort_keys=True).encode()).hexdigest()[:12]
