"""Small helpers shared by the website's JSON endpoints (accounts, Coffee Club, orders)."""

import json
from functools import wraps

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

MAX_BODY = 16 * 1024


def error(message, status=400, errors=None):
    data = {"error": message}
    if errors:
        data["errors"] = errors
    return JsonResponse(data, status=status)


def read_json(request, max_bytes=MAX_BODY):
    """The request body as a dict, or None when it is missing, too large or not a JSON object."""
    if len(request.body) > max_bytes:
        return None
    try:
        payload = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def text(payload, key, limit):
    value = payload.get(key, "")
    return str(value).strip()[:limit + 1] if value is not None else ""


def client_ip(request):
    forwarded = request.headers.get("X-Forwarded-For", "")
    return forwarded.split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


def too_many(scope, ident, limit, window):
    """True once `ident` has used `limit` attempts of `scope` in the last `window` seconds."""
    key = f"throttle:{scope}:{ident}"
    if cache.add(key, 1, window):
        return False
    try:
        count = cache.incr(key)
    except ValueError:
        cache.set(key, 1, window)
        return False
    return count > limit


def api_view(methods):
    """A JSON endpoint for the website: token auth, so no CSRF cookie; answers CORS preflight."""

    def decorator(view):
        @csrf_exempt
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.method == "OPTIONS":
                return JsonResponse({}, status=204)
            if request.method not in methods:
                return error("Method not allowed.", 405)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
