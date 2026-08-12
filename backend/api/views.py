from datetime import timedelta

from django.db.models import Avg, Q
from django.db.models.functions import TruncWeek
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import viewsets
from rest_framework.decorators import api_view
from rest_framework.response import Response

from reviews.models import Property, Review, ScrapeRun, Topic, TopicMention

from .serializers import (
    PropertySerializer,
    ReviewSerializer,
    ScrapeRunSerializer,
)


class PropertyViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Property.objects.all()
    serializer_class = PropertySerializer
    # Only 4 rows, used to populate a filter dropdown - a flat list is more
    # useful to the frontend here than a paginated envelope.
    pagination_class = None


class ReviewViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ReviewSerializer

    def get_queryset(self):
        qs = Review.objects.select_related("property").prefetch_related("topic_mentions__topic")
        params = self.request.query_params

        property_slug = params.get("property")
        if property_slug:
            qs = qs.filter(property__slug=property_slug)

        date_from = parse_date(params.get("date_from") or "")
        if date_from:
            qs = qs.filter(review_date__gte=date_from)
        date_to = parse_date(params.get("date_to") or "")
        if date_to:
            qs = qs.filter(review_date__lte=date_to)

        topic_slug = params.get("topic")
        sentiment = params.get("sentiment")
        if topic_slug:
            # Topic + sentiment together means "this review mentioned this
            # topic with this polarity" (same TopicMention row). Topic alone
            # means the topic was mentioned at all, either polarity.
            mention_filter = {"topic_mentions__topic__slug": topic_slug}
            if sentiment in (TopicMention.POSITIVE, TopicMention.NEGATIVE):
                mention_filter["topic_mentions__polarity"] = sentiment
            qs = qs.filter(**mention_filter).distinct()
        elif sentiment == TopicMention.POSITIVE:
            # Sentiment alone (no topic) reads straight off Booking's own
            # positive/negative text split, not off the keyword classifier -
            # a review can have negative text that didn't match any topic
            # keyword, and it should still show up under sentiment=negative.
            qs = qs.exclude(positive_text="")
        elif sentiment == TopicMention.NEGATIVE:
            qs = qs.exclude(negative_text="")

        search = params.get("search")
        if search:
            qs = qs.filter(
                Q(reviewer_name__icontains=search)
                | Q(positive_text__icontains=search)
                | Q(negative_text__icontains=search)
            )

        return qs


class ScrapeRunViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ScrapeRun.objects.select_related("property").all()
    serializer_class = ScrapeRunSerializer


def _current_and_previous_range(date_from, date_to):
    """Resolve the "current" period plus an equal-length immediately-prior
    "previous" period, for week-over-week style comparisons. Defaults to
    the trailing 7 days (today inclusive) when no range is given, since
    that's the dashboard's default "this week vs last week" view."""
    start = parse_date(date_from) if date_from else None
    end = parse_date(date_to) if date_to else None
    if not start or not end or start > end:
        end = timezone.localdate()
        start = end - timedelta(days=6)

    length = (end - start).days + 1
    previous_end = start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=length - 1)
    return start, end, previous_start, previous_end


def _period_metrics(queryset, start, end):
    period_qs = queryset.filter(review_date__gte=start, review_date__lte=end)
    review_count = period_qs.count()
    avg_score = period_qs.aggregate(avg=Avg("score"))["avg"]
    negative_count = period_qs.exclude(negative_text="").count()
    positive_count = period_qs.exclude(positive_text="").count()
    return {
        "review_count": review_count,
        "avg_score": round(float(avg_score), 2) if avg_score is not None else None,
        "positive_count": positive_count,
        "negative_count": negative_count,
        "negative_share": round(negative_count / review_count, 3) if review_count else None,
    }


def _metrics_delta(current, previous):
    def diff(key):
        c, p = current[key], previous[key]
        return None if c is None or p is None else round(c - p, 3)

    return {
        "avg_score": diff("avg_score"),
        "review_count": current["review_count"] - previous["review_count"],
        "negative_share": diff("negative_share"),
    }


@api_view(["GET"])
def stats_summary(request):
    """Current period vs. the immediately preceding period of equal length
    (default: this week vs last week), overall and per property."""
    start, end, previous_start, previous_end = _current_and_previous_range(
        request.query_params.get("date_from"), request.query_params.get("date_to")
    )
    date_range = {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "previous_start": previous_start.isoformat(),
        "previous_end": previous_end.isoformat(),
    }

    property_slug = request.query_params.get("property")
    if property_slug:
        prop = get_object_or_404(Property, slug=property_slug)
        qs = Review.objects.filter(property=prop)
        current = _period_metrics(qs, start, end)
        previous = _period_metrics(qs, previous_start, previous_end)
        return Response(
            {
                "date_range": date_range,
                "overall": {
                    "property": prop.slug,
                    "current": current,
                    "previous": previous,
                    "delta": _metrics_delta(current, previous),
                },
                "properties": [],
            }
        )

    overall_qs = Review.objects.all()
    overall_current = _period_metrics(overall_qs, start, end)
    overall_previous = _period_metrics(overall_qs, previous_start, previous_end)

    properties_data = []
    for prop in Property.objects.all():
        qs = Review.objects.filter(property=prop)
        current = _period_metrics(qs, start, end)
        previous = _period_metrics(qs, previous_start, previous_end)
        properties_data.append(
            {
                "property": prop.slug,
                "property_name": prop.name,
                "current": current,
                "previous": previous,
                "delta": _metrics_delta(current, previous),
            }
        )

    return Response(
        {
            "date_range": date_range,
            "overall": {
                "property": None,
                "current": overall_current,
                "previous": overall_previous,
                "delta": _metrics_delta(overall_current, overall_previous),
            },
            "properties": properties_data,
        }
    )


@api_view(["GET"])
def stats_trends(request):
    """Weekly (Monday-start) review volume/score, for the trend chart.
    Defaults to the trailing 12 weeks when no date range is given."""
    property_slug = request.query_params.get("property")
    qs = Review.objects.all()
    if property_slug:
        qs = qs.filter(property__slug=property_slug)

    start = parse_date(request.query_params.get("date_from") or "")
    end = parse_date(request.query_params.get("date_to") or "")
    if not start or not end or start > end:
        end = timezone.localdate()
        start = end - timedelta(weeks=12)

    qs = qs.filter(review_date__gte=start, review_date__lte=end)

    buckets = {}
    for review in qs.annotate(week=TruncWeek("review_date")).values(
        "week", "score", "positive_text", "negative_text"
    ):
        bucket = buckets.setdefault(
            review["week"], {"scores": [], "positive_count": 0, "negative_count": 0}
        )
        bucket["scores"].append(review["score"])
        if review["positive_text"]:
            bucket["positive_count"] += 1
        if review["negative_text"]:
            bucket["negative_count"] += 1

    results = []
    for week_start in sorted(buckets):
        bucket = buckets[week_start]
        scores = bucket["scores"]
        results.append(
            {
                "week_start": week_start.isoformat(),
                "review_count": len(scores),
                "avg_score": round(float(sum(scores) / len(scores)), 2) if scores else None,
                "positive_count": bucket["positive_count"],
                "negative_count": bucket["negative_count"],
            }
        )

    return Response(
        {
            "date_range": {"start": start.isoformat(), "end": end.isoformat()},
            "property": property_slug,
            "weeks": results,
        }
    )


@api_view(["GET"])
def stats_topics(request):
    """Positive/negative mention counts per topic. Unlike summary/trends,
    this defaults to all-time (not a recent window) - it's meant to show
    the overall topic landscape, not recent movement."""
    property_slug = request.query_params.get("property")
    date_from = parse_date(request.query_params.get("date_from") or "")
    date_to = parse_date(request.query_params.get("date_to") or "")

    reviews_qs = Review.objects.all()
    if property_slug:
        reviews_qs = reviews_qs.filter(property__slug=property_slug)
    if date_from:
        reviews_qs = reviews_qs.filter(review_date__gte=date_from)
    if date_to:
        reviews_qs = reviews_qs.filter(review_date__lte=date_to)

    total_reviews = reviews_qs.count()

    results = []
    for topic in Topic.objects.all():
        positive_count = TopicMention.objects.filter(
            topic=topic, polarity=TopicMention.POSITIVE, review__in=reviews_qs
        ).count()
        negative_count = TopicMention.objects.filter(
            topic=topic, polarity=TopicMention.NEGATIVE, review__in=reviews_qs
        ).count()
        results.append(
            {
                "topic": topic.slug,
                "topic_name": topic.name,
                "positive_count": positive_count,
                "negative_count": negative_count,
                "positive_share": round(positive_count / total_reviews, 3) if total_reviews else None,
                "negative_share": round(negative_count / total_reviews, 3) if total_reviews else None,
            }
        )

    return Response(
        {
            "date_range": {
                "start": date_from.isoformat() if date_from else None,
                "end": date_to.isoformat() if date_to else None,
            },
            "property": property_slug,
            "total_reviews": total_reviews,
            "topics": results,
        }
    )
