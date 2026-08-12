from django.core.management.base import BaseCommand

from reviews.classification import classify_review
from reviews.models import Review, Topic, TopicMention


class Command(BaseCommand):
    help = (
        "Classify reviews into topics/polarity by keyword-matching "
        "positive_text and negative_text against the Topic taxonomy."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--property",
            dest="property_slug",
            default=None,
            help="Only classify reviews for this property slug (default: all).",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help=(
                "Delete existing topic mentions for the targeted reviews before "
                "reclassifying. Use this after editing Topic.keywords, since a "
                "plain rerun only adds new mentions and won't remove stale ones."
            ),
        )

    def handle(self, *args, **options):
        topics = list(Topic.objects.all())
        if not topics:
            self.stderr.write(self.style.ERROR("No topics found — run migrations first."))
            return
        if not any(t.keywords for t in topics):
            self.stderr.write(self.style.ERROR("No topic keywords configured — nothing to match."))
            return

        reviews = Review.objects.all()
        if options["property_slug"]:
            reviews = reviews.filter(property__slug=options["property_slug"])
            if not reviews.exists():
                self.stderr.write(self.style.ERROR("No matching property found."))
                return

        if options["reset"]:
            deleted, _ = TopicMention.objects.filter(review__in=reviews).delete()
            self.stdout.write(f"Cleared {deleted} existing topic mentions.")

        reviews_classified = 0
        mentions_created = 0
        for review in reviews.iterator():
            for mention in classify_review(review, topics):
                _, created = TopicMention.objects.get_or_create(
                    review=review,
                    topic=mention["topic"],
                    polarity=mention["polarity"],
                    defaults={"matched_keywords": mention["matched_keywords"]},
                )
                if created:
                    mentions_created += 1
            reviews_classified += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Classified {reviews_classified} reviews, created {mentions_created} new topic mentions."
            )
        )
