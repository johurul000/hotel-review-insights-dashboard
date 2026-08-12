from django.contrib import admin

from .models import Property, Review, ScrapeRun, Topic, TopicMention


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ["name", "city", "slug", "booking_url"]
    search_fields = ["name", "city"]


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name"]


class TopicMentionInline(admin.TabularInline):
    model = TopicMention
    extra = 0
    readonly_fields = ["topic", "polarity", "matched_keywords"]
    can_delete = False


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["property", "reviewer_name", "score", "review_date", "scraped_at"]
    list_filter = ["property", "review_date", "score"]
    search_fields = ["reviewer_name", "positive_text", "negative_text"]
    date_hierarchy = "review_date"
    readonly_fields = ["content_hash", "scraped_at", "raw_json"]
    inlines = [TopicMentionInline]


@admin.register(ScrapeRun)
class ScrapeRunAdmin(admin.ModelAdmin):
    list_display = ["property", "status", "started_at", "finished_at", "reviews_found", "reviews_new"]
    list_filter = ["status", "property"]
    readonly_fields = ["started_at"]
