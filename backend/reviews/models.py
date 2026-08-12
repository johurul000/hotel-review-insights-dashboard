from django.db import models


class Property(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    city = models.CharField(max_length=100, default="Sydney")
    booking_url = models.URLField(
        help_text="Canonical Booking.com property page (no tracking/affiliate params)."
    )

    class Meta:
        verbose_name_plural = "properties"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Topic(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    keywords = models.JSONField(
        default=list,
        blank=True,
        help_text="Keyword list used for rule-based classification (filled in Phase 3).",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Review(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="reviews")

    # Booking.com's own review ID when available from the captured JSON;
    # not always present, so dedup relies on content_hash instead.
    external_id = models.CharField(max_length=100, blank=True)

    # sha256 of (property, reviewer_name, review_date, positive_text,
    # negative_text) -- the real dedup key, since Booking.com doesn't
    # reliably expose a stable public review ID in every response shape.
    content_hash = models.CharField(max_length=64)

    reviewer_name = models.CharField(max_length=200, blank=True)
    reviewer_country = models.CharField(max_length=100, blank=True)
    room_type = models.CharField(max_length=200, blank=True)
    stay_type = models.CharField(
        max_length=100, blank=True, help_text="e.g. Couple, Family, Solo traveler, Business"
    )

    score = models.DecimalField(max_digits=3, decimal_places=1, help_text="Booking.com 0-10 scale")
    review_date = models.DateField()

    positive_text = models.TextField(blank=True)
    negative_text = models.TextField(blank=True)
    language = models.CharField(max_length=10, blank=True)

    scraped_at = models.DateTimeField(auto_now_add=True)
    raw_json = models.JSONField(
        null=True, blank=True, help_text="Original captured payload, kept for reprocessing."
    )

    topics = models.ManyToManyField(Topic, through="TopicMention", related_name="reviews")

    class Meta:
        ordering = ["-review_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["property", "content_hash"], name="unique_review_per_property"
            )
        ]
        indexes = [
            models.Index(fields=["property", "review_date"]),
            models.Index(fields=["review_date"]),
        ]

    def __str__(self):
        return f"{self.property.name} - {self.reviewer_name or 'Anonymous'} ({self.review_date})"


class TopicMention(models.Model):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    POLARITY_CHOICES = [(POSITIVE, "Positive"), (NEGATIVE, "Negative")]

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="topic_mentions")
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="mentions")
    polarity = models.CharField(max_length=10, choices=POLARITY_CHOICES)
    matched_keywords = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["review", "topic", "polarity"], name="unique_topic_mention"
            )
        ]

    def __str__(self):
        return f"{self.review_id} - {self.topic.name} ({self.polarity})"


class ScrapeRun(models.Model):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    STATUS_CHOICES = [
        (RUNNING, "Running"),
        (SUCCESS, "Success"),
        (PARTIAL, "Partial"),
        (FAILED, "Failed"),
    ]

    property = models.ForeignKey(
        Property,
        on_delete=models.CASCADE,
        related_name="scrape_runs",
        null=True,
        blank=True,
        help_text="Null means this run covered all properties.",
    )
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=RUNNING)
    reviews_found = models.IntegerField(default=0)
    reviews_new = models.IntegerField(default=0)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        target = self.property.name if self.property else "all properties"
        return f"{target} - {self.started_at:%Y-%m-%d %H:%M} ({self.status})"
