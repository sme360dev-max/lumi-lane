"""Public website content as JSON: words, opening hours, photos, news posts and the loyalty programme."""

from django.db.models import Max
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.formats import date_format
from django.views.decorators.http import require_GET

from .models import LoyaltyProgram, NewsPost, SitePhoto, SiteText, money
from .text import content_version, opening_hours, site_photos, site_text

NEWS_LIMIT = 50


def paragraphs(text):
    """Blocks separated by an empty line, with single line breaks kept inside a block."""
    return [p.strip() for p in text.replace("\r\n", "\n").split("\n\n") if p.strip()]


def news_posts(request):
    posts = (
        NewsPost.objects.filter(is_published=True, published_at__lte=timezone.now())
        .defer("cover")
        .order_by("-is_pinned", "-published_at", "-id")[:NEWS_LIMIT]
    )
    # has_cover without loading every image: one cheap query for the ids that have one.
    with_cover = set(
        NewsPost.objects.filter(pk__in=[p.pk for p in posts], cover__isnull=False).values_list("pk", flat=True)
    )
    result = []
    for post in posts:
        local = timezone.localtime(post.published_at)
        image = None
        if post.pk in with_cover:
            path = f"/api/news/{post.slug}/cover/?v={int(post.updated_at.timestamp())}"
            image = {"url": request.build_absolute_uri(path), "alt": post.cover_alt}
        result.append({
            "id": post.slug,
            "title": post.title,
            "kind": post.kind,
            "kindLabel": post.get_kind_display(),
            "excerpt": post.excerpt,
            "body": paragraphs(post.body),
            "publishedAt": post.published_at.isoformat(),
            "dateLabel": date_format(local, "j F Y"),
            "pinned": post.is_pinned,
            "image": image,
            "link": {"url": post.link_url, "label": post.link_label or "Read more"} if post.link_url else None,
        })
    return result


def loyalty():
    program = LoyaltyProgram.load()
    return {
        "active": program.is_active,
        "name": program.name,
        "stampsRequired": program.stamps_required,
        "stampRule": program.stamp_rule,
        "minSpend": money(program.min_spend) or None,
        "reward": {"title": program.reward_title, "value": money(program.reward_value) or None},
        "milestones": [
            {"at": m.at_stamp, "title": m.title, "value": money(m.value) or None}
            for m in program.milestones.filter(at_stamp__lt=program.stamps_required)
        ],
        "expiryDays": program.expiry_days,
        "howItWorks": paragraphs(program.how_it_works),
        "terms": paragraphs(program.terms),
    }


def last_updated():
    stamps = [m.objects.aggregate(m=Max("updated_at"))["m"] for m in (SiteText, SitePhoto, NewsPost, LoyaltyProgram)]
    stamps = [s for s in stamps if s]
    return max(stamps).isoformat() if stamps else None


def _json(data):
    response = JsonResponse(data, json_dumps_params={"ensure_ascii": False})
    response["Cache-Control"] = "public, max-age=60"
    return response


@require_GET
def content_all(request):
    """Everything the website build needs in one call (scripts/fetch-content.mjs)."""
    return _json({
        "version": content_version(),
        "text": site_text(),
        "hours": opening_hours(),
        "images": site_photos(),
        "news": news_posts(request),
        "loyalty": loyalty(),
        "updatedAt": last_updated(),
    })


@require_GET
def news_list(request):
    return _json({"news": news_posts(request)})


@require_GET
def loyalty_detail(request):
    return _json({"loyalty": loyalty()})


@require_GET
def news_cover(request, slug):
    post = get_object_or_404(NewsPost, slug=slug)
    if not post.cover or not (post.is_live or request.user.is_staff):
        raise Http404
    response = HttpResponse(bytes(post.cover), content_type="image/webp")
    response["Cache-Control"] = "public, max-age=604800, immutable" if request.GET.get("v") else "public, max-age=300"
    return response


@require_GET
def content_photo(request, digest):
    """An uploaded photo, for the website's build and the admin. Its address changes with the picture."""
    photo = SitePhoto.objects.filter(digest=digest).first()
    if photo is None:
        raise Http404
    response = HttpResponse(bytes(photo.data), content_type=photo.content_type)
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    return response
