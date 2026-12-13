"""
Build the static website again after its content changes.

The website is a static export on Cloudflare Pages, so its words and photos are baked in at build time.
`WEBSITE_DEPLOY_HOOK_URL` (Cloudflare Pages → Settings → Builds → Deploy hooks) starts a build:
- Website content is saved first and goes online when someone presses Publish (`publish`).
- News posts and the loyalty programme also load live in the browser, so they show within a minute;
  saving one asks for a build as well, for search engines (`request_rebuild`).
- On a developer's computer there is nothing to publish: saving Website content brings it straight
  into website/, where `npm run dev` shows it (`refresh_local`).
"""

import json
import logging
import shutil
import subprocess
import threading
from datetime import timedelta

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from .models import Publish
from .text import content_version

logger = logging.getLogger(__name__)

THROTTLE_SECONDS = 60
CACHE_KEY = "content:website-rebuild"
BUILD_TIME = timedelta(minutes=12)

SENT, SOON, OFF = "sent", "soon", "off"

WEBSITE_DIR = settings.BASE_DIR.parent / "website"
PULL_SECONDS = 90  # a new photo is prepared in several sizes
_pulling = threading.Lock()


def _post(url):
    try:
        response = requests.post(url, timeout=10)
        response.raise_for_status()
    except requests.RequestException as problem:
        logger.error("Website deploy hook failed: %s", type(problem).__name__)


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


def can_publish():
    return bool(settings.WEBSITE_DEPLOY_HOOK_URL)


def publish(user):
    """Start a build with the saved content. Returns True when the host accepted it."""
    ok = False
    try:
        ok = requests.post(settings.WEBSITE_DEPLOY_HOOK_URL, timeout=20).ok
    except requests.RequestException as problem:
        # the hook's address is a secret and requests puts it in its messages: log the kind only
        logger.error("Publishing the website failed: %s", type(problem).__name__)
    Publish.objects.create(user=user, version=content_version(), ok=ok)
    return ok


def has_local_website():
    """Saving also updates website/ beside this backend: local development only, and not when Publish is set up."""
    return settings.DEBUG and not can_publish() and (WEBSITE_DIR / "node_modules").is_dir()


def refresh_local():
    """Run `npm run content:pull` in website/. Returns True when website/ now has everything saved here."""
    node = shutil.which("node")
    if not node:
        logger.error("Updating website/ failed: node was not found")
        return False
    try:
        with _pulling:  # two saves at once must not write the same files
            subprocess.run([node, "scripts/fetch-content.mjs"], cwd=WEBSITE_DIR, timeout=PULL_SECONDS, check=True)
        # the script carries on with its old copy when it cannot reach the API, so look at what it wrote
        pulled = json.loads((WEBSITE_DIR / "public/content-version.json").read_text(encoding="utf-8"))
        return pulled.get("version") == content_version()
    except (OSError, ValueError, subprocess.SubprocessError) as problem:
        logger.error("Updating website/ failed: %s", problem)
        return False


def online_version():
    """The content version the website online was built with, or None when it can't be told."""
    if not settings.PUBLIC_WEBSITE_URL:
        return None
    try:
        response = requests.get(f"{settings.PUBLIC_WEBSITE_URL}/content-version.json", timeout=6, headers={"Cache-Control": "no-cache"})
        version = response.json().get("version") if response.ok else None
    except (requests.RequestException, ValueError, AttributeError):
        return None
    return version if isinstance(version, str) else None


def website_state():
    """"live": the website shows everything saved here; "building": published, on its way; "waiting":
    saved but not published; "unknown": the website could not be asked."""
    saved, online = content_version(), online_version()
    if online == saved:
        return "live"
    last = Publish.objects.first()
    if last and last.ok and last.version == saved and last.created_at > timezone.now() - BUILD_TIME:
        return "building"
    return "unknown" if online is None else "waiting"
