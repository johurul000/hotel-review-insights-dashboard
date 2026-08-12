"""Review capture: prefer the JSON Booking.com's own reviews page fetches
from its private GraphQL API (`/dml/graphql`), fall back to DOM parsing if
nothing useful was intercepted.

Booking's GraphQL schema is private, undocumented, and not guaranteed
stable, so this deliberately does not hardcode a query name or response
shape. Instead it sniffs every JSON response that looks review-related and
scans it structurally for review-shaped objects. The DOM fallback selectors
are similarly best-effort and expected to go stale as Booking.com's markup
changes — this is the honest trade-off documented in PROGRESS.md/README.
"""

import re
from datetime import date, datetime, timezone
from decimal import Decimal

from .browser import human_delay

MAX_PAGES = 20

BLOCK_MARKERS = [
    "challenge-container",
    "pardon our interruption",
    "__challenge",
    "px-captcha",
    "captcha-container",
]

DOM_REVIEW_CARD = '[data-testid="review-card"]'

# Aliases per canonical field: the whole matched object's subtree is
# searched (DFS) and the first key present (case-insensitive), in this
# priority order, wins. Deliberately generous — and includes the specific
# nested key names Booking's `reviewListFrontend` GraphQL query happened to
# use at discovery time (e.g. guestDetails.username, textDetails.positiveText)
# alongside generic guesses, so this keeps working if the field names it
# picks shift slightly, but not if the schema is restructured entirely.
JSON_FIELD_ALIASES = {
    "external_id": ["reviewUrl", "id", "reviewId", "review_id"],
    "reviewer_name": ["username", "reviewerName", "guestName", "authorName", "userName"],
    "reviewer_country": ["countryName", "reviewerCountry", "country", "userCountry"],
    "room_type": ["roomTypeName", "roomType", "room", "name"],
    "stay_type": ["guestTypeTranslation", "customerType", "travelType", "stayType", "travellerType"],
    "score": ["reviewScore", "score", "rating", "averageScore"],
    "review_date": ["reviewedDate", "date", "reviewDate", "checkoutDate", "createdDate"],
    "positive_text": ["positiveText", "positive", "pros", "textPositive", "praise"],
    "negative_text": ["negativeText", "negative", "cons", "textNegative", "complaint"],
    "language": ["lang", "language", "languageCode", "locale"],
}

# A JSON object qualifies as a review record if its own `__typename` (a
# GraphQL convention, so a reasonably stable signal even though the schema
# itself is private/undocumented) mentions "review", AND it actually carries
# review content -- either recognizable flat keys, or the nested
# guestDetails/textDetails sub-objects Booking's ReviewCard type uses. This
# two-part check is what keeps metadata nodes like ReviewScoreFilter or
# ReviewSorter (typename also contains "review") from being mistaken for
# real review records.
REVIEW_SIGNAL_KEYS = {
    "positive",
    "positivetext",
    "negative",
    "negativetext",
    "pros",
    "cons",
    "reviewscore",
    "reviewerscore",
    "reviewtitle",
}
REVIEW_CONTAINER_KEYS = {"textdetails", "guestdetails"}

DATE_FORMATS = ["%d %B %Y", "%B %d, %Y", "%d/%m/%Y", "%Y-%m-%dT%H:%M:%S"]


class BlockedError(Exception):
    """Raised when a WAF/CAPTCHA challenge is detected for a property."""


def detect_blocked(page):
    try:
        content = page.content()
    except Exception:
        return False
    lowered = content.lower()
    return any(marker in lowered for marker in BLOCK_MARKERS)


def _iter_json_objects(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _iter_json_objects(value)
    elif isinstance(node, list):
        for item in node:
            yield from _iter_json_objects(item)


def _shallow_key_set(obj):
    """Own keys plus, one level down, the keys of any nested dict values --
    enough to see e.g. textDetails.positiveText without doing a full walk."""
    keys = {k.lower() for k in obj.keys()}
    for v in obj.values():
        if isinstance(v, dict):
            keys |= {k.lower() for k in v.keys()}
    return keys


def _looks_like_review(obj):
    typename = str(obj.get("__typename", "")).lower()
    if "review" not in typename:
        return False
    keys = _shallow_key_set(obj)
    return bool(keys & REVIEW_SIGNAL_KEYS) or REVIEW_CONTAINER_KEYS <= keys


def find_review_objects(json_bodies):
    found = []
    for body in json_bodies:
        for obj in _iter_json_objects(body):
            if _looks_like_review(obj):
                found.append(obj)
    return found


def _first_present(obj, keys):
    """DFS through the whole (single-review) subtree collecting the first
    scalar value seen per alias key, then return by `keys` priority order --
    handles aliases that live a level or two deep, like
    guestDetails.username or textDetails.positiveText."""
    alias_set = {k.lower() for k in keys}
    matches = {}
    stack = [obj]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for k, v in node.items():
                lower_k = k.lower()
                if isinstance(v, (dict, list)):
                    stack.append(v)
                elif lower_k in alias_set and v not in (None, "") and lower_k not in matches:
                    matches[lower_k] = v
        elif isinstance(node, list):
            stack.extend(node)
    for key in keys:
        if key.lower() in matches:
            return matches[key.lower()]
    return None


def normalize_json_review(obj):
    out = {"raw_json": obj}
    for field, aliases in JSON_FIELD_ALIASES.items():
        out[field] = _first_present(obj, aliases)
    return out


def _to_score(value):
    if value is None:
        return None
    if isinstance(value, (int, float, Decimal)):
        num = float(value)
    else:
        match = re.search(r"\d+(\.\d+)?", str(value))
        if not match:
            return None
        num = float(match.group())
    num = max(0.0, min(10.0, num))
    return Decimal(str(round(num, 1)))


def _to_date(value):
    if value is None:
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc).date()
        except (ValueError, OverflowError, OSError):
            return None
    text = str(value).strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        pass
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def coerce_review_fields(d):
    """Turn a loosely-typed extracted dict into the shape Review rows need.
    Returns None if the two mandatory model fields (score, review_date)
    couldn't be resolved."""
    score = _to_score(d.get("score"))
    review_date = _to_date(d.get("review_date"))
    if score is None or review_date is None:
        return None
    return {
        "external_id": str(d.get("external_id") or "")[:100],
        "reviewer_name": str(d.get("reviewer_name") or "")[:200],
        "reviewer_country": str(d.get("reviewer_country") or "")[:100],
        "room_type": str(d.get("room_type") or "")[:200],
        "stay_type": str(d.get("stay_type") or "")[:100],
        "score": score,
        "review_date": review_date,
        "positive_text": str(d.get("positive_text") or ""),
        "negative_text": str(d.get("negative_text") or ""),
        "language": str(d.get("language") or "")[:10],
        "raw_json": d.get("raw_json"),
    }


def _text_or_blank(locator):
    try:
        if locator.count() == 0:
            return ""
        return locator.first.inner_text().strip()
    except Exception:
        return ""


def _parse_dom_reviews(page):
    """Best-effort fallback using Booking.com's (undocumented, unstable)
    review-card testids. Per-card try/except so one malformed card doesn't
    lose the rest of the page."""
    cards = page.locator(DOM_REVIEW_CARD)
    try:
        count = cards.count()
    except Exception:
        return []

    results = []
    for i in range(count):
        card = cards.nth(i)
        try:
            raw = {
                "reviewer_name": _text_or_blank(card.locator('[data-testid="review-avatar-username"]')),
                "reviewer_country": _text_or_blank(
                    card.locator('[data-testid="review-avatar-nationality"]')
                ),
                "score": _text_or_blank(card.locator('[data-testid="review-score"]')),
                "review_date": _text_or_blank(card.locator('[data-testid="review-date"]')),
                "positive_text": _text_or_blank(card.locator('[data-testid="review-positive-text"]')),
                "negative_text": _text_or_blank(card.locator('[data-testid="review-negative-text"]')),
                "raw_json": {"dom_text": card.inner_text()},
            }
        except Exception:
            continue
        coerced = coerce_review_fields(raw)
        if coerced:
            results.append(coerced)
    return results


def _open_reviews_tab(page):
    try:
        link = page.get_by_role("link", name=re.compile("review", re.I)).first
        if link.count():
            link.click(timeout=5000)
    except Exception:
        pass


def _go_to_next_page(page):
    try:
        next_btn = page.get_by_role("button", name=re.compile("^next", re.I)).first
        if next_btn.count() == 0 or next_btn.is_disabled():
            return False
        next_btn.click(timeout=5000)
        return True
    except Exception:
        return False


def iter_review_pages(page, booking_url):
    """Navigate to a property's reviews and yield one list of normalized
    review dicts per page, newest-first. Raises BlockedError if a WAF/
    CAPTCHA challenge is detected at any point."""
    captured_bodies = []

    def on_response(response):
        url = response.url.lower()
        if "graphql" not in url and "review" not in url:
            return
        if "json" not in response.headers.get("content-type", ""):
            return
        try:
            captured_bodies.append(response.json())
        except Exception:
            pass

    page.on("response", on_response)

    page.goto(booking_url, wait_until="domcontentloaded", timeout=30000)
    human_delay()
    if detect_blocked(page):
        raise BlockedError(f"WAF/CAPTCHA challenge detected loading {booking_url}")

    _open_reviews_tab(page)
    human_delay()
    if detect_blocked(page):
        raise BlockedError(f"WAF/CAPTCHA challenge detected after opening reviews tab at {booking_url}")

    for _ in range(MAX_PAGES):
        captured_bodies.clear()
        page.wait_for_timeout(1500)  # let in-flight XHRs from nav/click land

        review_objects = find_review_objects(captured_bodies)
        if review_objects:
            reviews = [
                r for r in (coerce_review_fields(normalize_json_review(o)) for o in review_objects) if r
            ]
            method = "network"
        else:
            reviews = _parse_dom_reviews(page)
            method = "dom_fallback"

        if not reviews:
            break

        for r in reviews:
            r["_capture_method"] = method
        yield reviews

        if not _go_to_next_page(page):
            break
        human_delay()
        if detect_blocked(page):
            raise BlockedError(f"WAF/CAPTCHA challenge detected during pagination at {booking_url}")
