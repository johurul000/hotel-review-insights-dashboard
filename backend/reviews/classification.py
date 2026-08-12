"""Keyword/rule-based topic classification.

Runs separately against Review.positive_text and Review.negative_text so
polarity comes for free from Booking.com's own split, rather than from any
sentiment model. Documented limitation: this misses sarcasm, negation
("not dirty at all"), and topics implied without a matching keyword.
"""
import re


def _build_pattern(keyword):
    """Compile a keyword/phrase into a whole-word regex that treats spaces
    and hyphens as interchangeable, so "check-in" also matches "check in"."""
    parts = [p for p in re.split(r"[\s-]+", keyword.strip()) if p]
    joined = r"[\s-]+".join(re.escape(p) for p in parts)
    return re.compile(rf"\b{joined}\b", re.IGNORECASE)


def match_keywords(text, keywords):
    """Return the subset of `keywords` found as whole words/phrases in `text`."""
    if not text:
        return []
    return [kw for kw in keywords if _build_pattern(kw).search(text)]


def classify_text(text, topics):
    """Match `text` against each topic's keyword list.

    Returns a list of (topic, matched_keywords) for topics with at least
    one hit.
    """
    results = []
    for topic in topics:
        matched = match_keywords(text, topic.keywords)
        if matched:
            results.append((topic, matched))
    return results


def classify_review(review, topics):
    """Classify one review's positive_text and negative_text separately.

    Returns a list of dicts: {"topic": Topic, "polarity": str,
    "matched_keywords": list[str]}, polarity taken from which text box
    matched rather than any sentiment inference.
    """
    from .models import TopicMention

    mentions = []
    for text, polarity in (
        (review.positive_text, TopicMention.POSITIVE),
        (review.negative_text, TopicMention.NEGATIVE),
    ):
        for topic, matched in classify_text(text, topics):
            mentions.append({"topic": topic, "polarity": polarity, "matched_keywords": matched})
    return mentions
