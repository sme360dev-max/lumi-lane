"""
Rebuild the static website after its wording changes.

The website is a static export on Cloudflare Pages, so page text is baked in at build time.
When WEBSITE_DEPLOY_HOOK_URL is set (Cloudflare Pages → Settings → Builds → Deploy hooks),
saving page text, a news post or the loyalty programme asks Cloudflare for a new build.
News and rewards also load live in the browser, so they show even before the build finishes.
"""

import logging
import threading

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import transaction

logger = logging.getLogger(__name__)

THROTTLE_SECONDS = 60
CACHE_KEY = "content:website-rebuild"

SENT, SOON, OFF = "sent", "soon", "off"


def _post(url):
    try:
        response = requests.post(url, timeout=10)
        response.raise_for_status()
    except requests.RequestException:
        logger.exception("Website deploy hook failed")


def request_rebuild(force=False):
    """Queue a website build after this transaction commits. Returns SENT, SOON (already queued) or OFF."""
    url = getattr(settings, "WEBSITE_DEPLOY_HOOK_URL", "")
    if not url:
        return OFF
    # One build covers every change saved in the next minute; Cloudflare also merges queued builds.
    if not cache.add(CACHE_KEY, True, THROTTLE_SECONDS) and not force:
        return SOON
    transaction.on_commit(lambda: threading.Thread(target=_post, args=(url,), daemon=True).start())
    return SENT


def rebuild_message(status, live=False):
    """What to tell the staff member after a save."""
    if status == OFF:
        if live:
            return "Saved. It shows on the website within a minute."
        return "Saved. Page text shows on the website after its next build (no deploy hook is set up yet)."
    if status == SOON:
        return "Saved. The website is already rebuilding and will include this in a couple of minutes."
    return "Saved. The website is rebuilding and will show this in a couple of minutes."
