from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase

from reviews.models import Property, Review, ScrapeRun, Topic, TopicMention


class ApiTestCase(APITestCase):
    """Shared fixture: one property, a handful of reviews spread across a
    "this week" / "last week" boundary so the summary endpoint's date math
    has something real to compare against."""

    def setUp(self):
        self.property = Property.objects.create(
            name="Test Hotel", slug="test-hotel", booking_url="https://example.com/hotel"
        )
        self.other_property = Property.objects.create(
            name="Other Hotel", slug="other-hotel", booking_url="https://example.com/other"
        )
        # These slugs are seeded by migrations 0002/0003 - reuse them rather
        # than creating new Topic rows, which would collide on the unique slug.
        self.cleanliness = Topic.objects.get(slug="cleanliness")
        self.staff = Topic.objects.get(slug="staff-service")

        self.today = timezone.localdate()

        def make_review(prop, days_ago, score, positive_text="", negative_text="", reviewer="Guest"):
            return Review.objects.create(
                property=prop,
                content_hash=f"hash-{prop.slug}-{days_ago}-{reviewer}",
                reviewer_name=reviewer,
                score=Decimal(str(score)),
                review_date=self.today - timezone.timedelta(days=days_ago),
                positive_text=positive_text,
                negative_text=negative_text,
            )

        # This week (0-6 days ago): 2 reviews, avg score 8.0
        self.r1 = make_review(self.property, 1, 9, positive_text="Very clean room", reviewer="Amy")
        self.r2 = make_review(self.property, 3, 7, negative_text="Dirty bathroom", reviewer="Bo")
        # Last week (7-13 days ago): 2 reviews, avg score 4.0
        self.r3 = make_review(self.property, 8, 5, negative_text="Staff were rude", reviewer="Cy")
        self.r4 = make_review(self.property, 10, 3, negative_text="Very dirty", reviewer="Dee")
        # Unrelated property, this week
        make_review(self.other_property, 1, 10, positive_text="Great staff", reviewer="Eve")

        TopicMention.objects.create(
            review=self.r1, topic=self.cleanliness, polarity="positive", matched_keywords=["clean"]
        )
        TopicMention.objects.create(
            review=self.r2, topic=self.cleanliness, polarity="negative", matched_keywords=["dirty"]
        )
        TopicMention.objects.create(
            review=self.r3, topic=self.staff, polarity="negative", matched_keywords=["staff"]
        )
        TopicMention.objects.create(
            review=self.r4, topic=self.cleanliness, polarity="negative", matched_keywords=["dirty"]
        )

        ScrapeRun.objects.create(
            property=self.property,
            status=ScrapeRun.SUCCESS,
            finished_at=timezone.now(),
            reviews_found=4,
            reviews_new=4,
        )


class PropertyApiTests(ApiTestCase):
    def test_list_properties_returns_flat_unpaginated_list(self):
        response = self.client.get("/api/properties/")
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.data, list)
        # Migrations 0002/0003 seed the 4 real Azzurro properties into every
        # test DB too, on top of the 2 this fixture adds.
        slugs = {p["slug"] for p in response.data}
        self.assertEqual(len(response.data), 6)
        self.assertIn("test-hotel", slugs)
        self.assertIn("other-hotel", slugs)


class ReviewApiTests(ApiTestCase):
    def test_list_is_paginated_and_includes_topic_mentions(self):
        response = self.client.get("/api/reviews/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 5)
        by_id = {r["id"]: r for r in response.data["results"]}
        self.assertEqual(
            by_id[self.r1.id]["topic_mentions"][0]["topic_slug"], "cleanliness"
        )

    def test_property_filter(self):
        response = self.client.get("/api/reviews/?property=test-hotel")
        self.assertEqual(response.data["count"], 4)

    def test_date_range_filter(self):
        response = self.client.get(
            f"/api/reviews/?date_from={self.today.isoformat()}&date_to={self.today.isoformat()}"
        )
        self.assertEqual(response.data["count"], 0)

    def test_topic_filter_matches_either_polarity(self):
        response = self.client.get("/api/reviews/?topic=cleanliness")
        ids = {r["id"] for r in response.data["results"]}
        self.assertEqual(ids, {self.r1.id, self.r2.id, self.r4.id})

    def test_topic_and_sentiment_filter_narrows_to_that_mention(self):
        response = self.client.get("/api/reviews/?topic=cleanliness&sentiment=negative")
        ids = {r["id"] for r in response.data["results"]}
        self.assertEqual(ids, {self.r2.id, self.r4.id})

    def test_sentiment_alone_reads_off_text_split_not_topic_mentions(self):
        # r3 has negative_text ("Staff were rude") but no cleanliness
        # mention - sentiment=negative with no topic should still include it.
        response = self.client.get("/api/reviews/?sentiment=negative")
        ids = {r["id"] for r in response.data["results"]}
        self.assertIn(self.r3.id, ids)

    def test_search_matches_review_text(self):
        response = self.client.get("/api/reviews/?search=rude")
        ids = {r["id"] for r in response.data["results"]}
        self.assertEqual(ids, {self.r3.id})


class StatsSummaryApiTests(ApiTestCase):
    def test_default_week_over_week_math(self):
        response = self.client.get("/api/stats/summary/?property=test-hotel")
        self.assertEqual(response.status_code, 200)
        overall = response.data["overall"]

        self.assertEqual(overall["current"]["review_count"], 2)
        self.assertEqual(overall["current"]["avg_score"], 8.0)
        self.assertEqual(overall["current"]["negative_count"], 1)
        self.assertEqual(overall["current"]["negative_share"], 0.5)

        self.assertEqual(overall["previous"]["review_count"], 2)
        self.assertEqual(overall["previous"]["avg_score"], 4.0)
        self.assertEqual(overall["previous"]["negative_count"], 2)
        self.assertEqual(overall["previous"]["negative_share"], 1.0)

        self.assertEqual(overall["delta"]["avg_score"], 4.0)
        self.assertEqual(overall["delta"]["review_count"], 0)
        self.assertEqual(overall["delta"]["negative_share"], -0.5)

    def test_no_property_filter_includes_per_property_breakdown(self):
        response = self.client.get("/api/stats/summary/")
        # 6 properties total: the 4 real ones seeded by migrations (0
        # reviews in this test DB) plus this fixture's 2.
        slugs = {p["property"] for p in response.data["properties"]}
        self.assertEqual(len(response.data["properties"]), 6)
        self.assertIn("test-hotel", slugs)
        self.assertIn("other-hotel", slugs)
        # overall aggregates across all properties: 3 reviews this week (r1, r2, Eve's)
        self.assertEqual(response.data["overall"]["current"]["review_count"], 3)

    def test_explicit_date_range_uses_equal_length_previous_period(self):
        start = self.today - timezone.timedelta(days=2)
        end = self.today
        response = self.client.get(
            f"/api/stats/summary/?property=test-hotel&date_from={start.isoformat()}&date_to={end.isoformat()}"
        )
        date_range = response.data["date_range"]
        self.assertEqual(date_range["start"], start.isoformat())
        self.assertEqual(date_range["end"], end.isoformat())
        # a 3-day current period should compare against the 3 days immediately before it
        expected_previous_end = (start - timezone.timedelta(days=1)).isoformat()
        expected_previous_start = (start - timezone.timedelta(days=3)).isoformat()
        self.assertEqual(date_range["previous_end"], expected_previous_end)
        self.assertEqual(date_range["previous_start"], expected_previous_start)


class StatsTrendsApiTests(ApiTestCase):
    def test_weekly_buckets_sum_to_total_reviews(self):
        response = self.client.get("/api/stats/trends/?property=test-hotel")
        self.assertEqual(response.status_code, 200)
        total = sum(week["review_count"] for week in response.data["weeks"])
        self.assertEqual(total, 4)


class StatsTopicsApiTests(ApiTestCase):
    def test_topic_counts_and_shares(self):
        response = self.client.get("/api/stats/topics/")
        self.assertEqual(response.data["total_reviews"], 5)
        by_slug = {t["topic"]: t for t in response.data["topics"]}

        self.assertEqual(by_slug["cleanliness"]["positive_count"], 1)
        self.assertEqual(by_slug["cleanliness"]["negative_count"], 2)
        self.assertEqual(by_slug["cleanliness"]["negative_share"], 0.4)

        self.assertEqual(by_slug["staff-service"]["negative_count"], 1)

    def test_property_filter_scopes_topic_counts(self):
        response = self.client.get("/api/stats/topics/?property=other-hotel")
        self.assertEqual(response.data["total_reviews"], 1)
        by_slug = {t["topic"]: t for t in response.data["topics"]}
        self.assertEqual(by_slug["cleanliness"]["positive_count"], 0)


class ScrapeRunApiTests(ApiTestCase):
    def test_list_scrape_runs(self):
        response = self.client.get("/api/scrape-runs/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["status"], "success")
