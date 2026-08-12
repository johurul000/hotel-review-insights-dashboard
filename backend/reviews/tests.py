import json

from django.core.management import call_command
from django.test import TestCase

from .classification import classify_review, match_keywords
from .management.commands.load_sample_data import DEFAULT_PATH
from .models import Property, Review, Topic, TopicMention

# One positive and one negative sentence per seeded topic, each written to
# hit that topic's own keyword dictionary (see migration 0003) and nothing
# unintended.
FIXTURES = {
    "cleanliness": {
        "positive_text": "The room was spotless and smelled fresh.",
        "negative_text": "The bathroom floor was dusty and there was mould on the tiles.",
    },
    "check-in-experience": {
        "positive_text": "Check-in was quick and the front desk staff had our keys ready.",
        "negative_text": "We queued for ages at reception before check-in.",
    },
    "staff-service": {
        "positive_text": "The staff were incredibly friendly and helpful throughout our stay.",
        "negative_text": "The receptionist was rude and unhelpful when we asked for a towel.",
    },
    "noise": {
        "positive_text": "The room was quiet with good soundproofing from the street.",
        "negative_text": "Very noisy at night, thin walls let in traffic noise.",
    },
    "facilities": {
        "positive_text": "Great gym and free wifi throughout the hotel.",
        "negative_text": "The air conditioning was broken and there was no breakfast on offer.",
    },
    "location": {
        "positive_text": "Fantastic central location, walking distance to the train station.",
        "negative_text": "Far from the city centre with no nearby transport.",
    },
    "room-condition": {
        "positive_text": "The bed and linen were comfortable and the room was spacious.",
        "negative_text": "The mattress was worn and the shower was broken.",
    },
    "value-for-money": {
        "positive_text": "Great value for money and reasonably priced for the area.",
        "negative_text": "Way overpriced for what you actually get.",
    },
}


class KeywordMatchingTests(TestCase):
    def test_matches_hyphen_and_space_variants(self):
        self.assertEqual(match_keywords("Easy check-in process", ["check-in"]), ["check-in"])
        self.assertEqual(match_keywords("The check in took ages", ["check-in"]), ["check-in"])

    def test_no_false_positive_on_word_boundary(self):
        # "cost" must not match inside "costume".
        self.assertEqual(match_keywords("The costume was fun", ["cost"]), [])

    def test_case_insensitive(self):
        self.assertEqual(match_keywords("STAFF were great", ["staff"]), ["staff"])

    def test_empty_text_returns_no_matches(self):
        self.assertEqual(match_keywords("", ["clean"]), [])


class ClassificationFixtureTests(TestCase):
    """Verifies every seeded topic's real keyword dictionary (migration
    0003) fires on both polarities, using one fixture sentence per topic."""

    def setUp(self):
        self.property = Property.objects.create(
            name="Test Hotel", slug="test-hotel", booking_url="https://example.com/hotel"
        )
        self.topics = list(Topic.objects.all())
        self.assertEqual(len(self.topics), 8, "expected the 8 seeded topics to exist")

    def _make_review(self, slug):
        fixture = FIXTURES[slug]
        return Review.objects.create(
            property=self.property,
            content_hash=f"hash-{slug}",
            score=8.0,
            review_date="2026-01-01",
            positive_text=fixture["positive_text"],
            negative_text=fixture["negative_text"],
        )

    def test_each_topic_matches_its_own_positive_and_negative_fixture(self):
        for topic in self.topics:
            with self.subTest(topic=topic.slug):
                review = self._make_review(topic.slug)
                mentions = classify_review(review, self.topics)
                hit_polarities = {
                    (m["topic"].slug, m["polarity"]) for m in mentions if m["topic"].slug == topic.slug
                }
                self.assertIn(
                    (topic.slug, TopicMention.POSITIVE),
                    hit_polarities,
                    f"{topic.slug} positive fixture did not match its own keywords",
                )
                self.assertIn(
                    (topic.slug, TopicMention.NEGATIVE),
                    hit_polarities,
                    f"{topic.slug} negative fixture did not match its own keywords",
                )


class ClassifyReviewsCommandTests(TestCase):
    def setUp(self):
        self.property = Property.objects.create(
            name="Test Hotel", slug="test-hotel", booking_url="https://example.com/hotel"
        )
        Review.objects.create(
            property=self.property,
            content_hash="hash-1",
            score=9.0,
            review_date="2026-01-01",
            positive_text="Very clean room and friendly staff.",
            negative_text="A bit noisy at night.",
        )

    def test_command_creates_topic_mentions_idempotently(self):
        call_command("classify_reviews")
        first_count = TopicMention.objects.count()
        self.assertGreater(first_count, 0)

        call_command("classify_reviews")
        self.assertEqual(TopicMention.objects.count(), first_count)

    def test_reset_flag_clears_and_reclassifies(self):
        call_command("classify_reviews")
        before = set(TopicMention.objects.values_list("review_id", "topic_id", "polarity"))

        call_command("classify_reviews", reset=True)
        after = set(TopicMention.objects.values_list("review_id", "topic_id", "polarity"))

        self.assertEqual(before, after)

    def test_property_filter_only_classifies_matching_property(self):
        other = Property.objects.create(
            name="Other Hotel", slug="other-hotel", booking_url="https://example.com/other"
        )
        Review.objects.create(
            property=other,
            content_hash="hash-2",
            score=7.0,
            review_date="2026-01-01",
            positive_text="Lovely pool and gym.",
            negative_text="",
        )

        call_command("classify_reviews", property_slug="test-hotel")

        self.assertTrue(TopicMention.objects.filter(review__property=self.property).exists())
        self.assertFalse(TopicMention.objects.filter(review__property=other).exists())


class LoadSampleDataCommandTests(TestCase):
    """Exercises the real bundled sample_data/sample_reviews.json against a
    fresh test DB (properties/topics come from migrations 0002/0003) —
    this is the Phase 4 verification: fresh DB + load_sample_data gives a
    fully populated, classifiable dataset."""

    def test_loads_bundled_sample_data_and_is_classifiable(self):
        with open(DEFAULT_PATH, encoding="utf-8") as f:
            expected_count = len(json.load(f))

        call_command("load_sample_data")

        self.assertEqual(Review.objects.count(), expected_count)
        self.assertEqual(Property.objects.filter(reviews__isnull=False).distinct().count(), 4)

        call_command("classify_reviews")
        self.assertGreater(TopicMention.objects.count(), 0)

    def test_rerun_skips_duplicates(self):
        call_command("load_sample_data")
        first_count = Review.objects.count()

        call_command("load_sample_data")

        self.assertEqual(Review.objects.count(), first_count)
