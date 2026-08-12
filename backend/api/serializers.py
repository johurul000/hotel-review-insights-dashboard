from rest_framework import serializers

from reviews.models import Property, Review, ScrapeRun, TopicMention


class PropertySerializer(serializers.ModelSerializer):
    class Meta:
        model = Property
        fields = ["id", "name", "slug", "city", "booking_url"]


class PropertyRefSerializer(serializers.ModelSerializer):
    """Slim Property representation for embedding in Review/ScrapeRun."""

    class Meta:
        model = Property
        fields = ["id", "name", "slug"]


class TopicMentionSerializer(serializers.ModelSerializer):
    topic_name = serializers.CharField(source="topic.name", read_only=True)
    topic_slug = serializers.CharField(source="topic.slug", read_only=True)

    class Meta:
        model = TopicMention
        fields = ["topic_name", "topic_slug", "polarity", "matched_keywords"]


class ReviewSerializer(serializers.ModelSerializer):
    property = PropertyRefSerializer(read_only=True)
    topic_mentions = TopicMentionSerializer(many=True, read_only=True)

    class Meta:
        model = Review
        fields = [
            "id",
            "property",
            "reviewer_name",
            "reviewer_country",
            "room_type",
            "stay_type",
            "score",
            "review_date",
            "positive_text",
            "negative_text",
            "language",
            "scraped_at",
            "topic_mentions",
        ]


class ScrapeRunSerializer(serializers.ModelSerializer):
    property = PropertyRefSerializer(read_only=True)

    class Meta:
        model = ScrapeRun
        fields = [
            "id",
            "property",
            "started_at",
            "finished_at",
            "status",
            "reviews_found",
            "reviews_new",
            "error_message",
        ]
