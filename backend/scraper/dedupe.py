"""Content-hash dedup, plus the DB lookups the incremental-update loop needs
to know when to stop paginating."""

import hashlib

# Reviews are fetched newest-first; once we've seen this many already-known
# reviews in a row, we've caught up to the last run and can stop paging.
SEEN_STREAK_THRESHOLD = 20


def compute_content_hash(property_slug, reviewer_name, review_date, positive_text, negative_text):
    raw = "|".join(
        [
            property_slug,
            (reviewer_name or "").strip().lower(),
            review_date.isoformat() if review_date else "",
            (positive_text or "").strip().lower(),
            (negative_text or "").strip().lower(),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def existing_hashes(property, hashes):
    """Bulk-check which of `hashes` already exist for this property."""
    if not hashes:
        return set()
    from reviews.models import Review

    return set(
        Review.objects.filter(property=property, content_hash__in=hashes).values_list(
            "content_hash", flat=True
        )
    )
