import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from reviews.models import Review

DEFAULT_PATH = Path(settings.BASE_DIR) / "sample_data" / "sample_reviews.json"


class Command(BaseCommand):
    help = (
        "Export the database's reviews to the sample-data JSON format consumed "
        "by `load_sample_data` -- the reverse direction of that command. Use "
        "this to refresh sample_data/sample_reviews.json after a fresh live "
        "scrape, so the bundled sample data stays in sync with what's actually "
        "been collected."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            default=str(DEFAULT_PATH),
            help=f"Where to write the JSON file (default: {DEFAULT_PATH}).",
        )
        parser.add_argument(
            "--property",
            dest="property_slug",
            default=None,
            help="Only export reviews for this property slug (default: all).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite the target file if it already exists. Without this, "
            "refuses to clobber an existing file -- the default path is the "
            "real, git-tracked sample dataset, so accidental overwrites are "
            "deliberately made to require an explicit flag.",
        )

    def handle(self, *args, **options):
        path = Path(options["path"])
        if path.exists() and not options["force"]:
            raise CommandError(
                f"{path} already exists. Pass --force to overwrite it, or --path "
                "to write somewhere else."
            )

        queryset = Review.objects.select_related("property").order_by(
            "property__slug", "review_date", "id"
        )
        if options["property_slug"]:
            queryset = queryset.filter(property__slug=options["property_slug"])

        rows = [self._serialize(review) for review in queryset]

        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False)
            f.write("\n")

        synthetic_count = sum(1 for r in rows if r["synthetic"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Exported {len(rows)} reviews to {path} "
                f"({synthetic_count} synthetic, {len(rows) - synthetic_count} real)."
            )
        )

    @staticmethod
    def _serialize(review):
        # Mirrors load_sample_data's round-trip contract exactly: that command
        # marks a row synthetic by writing raw_json={"synthetic": True} on
        # load, so a DB row is synthetic here iff raw_json matches that exact
        # marker. Real scraped rows carry their full GraphQL payload (or None,
        # if they themselves came from a prior non-synthetic sample-data
        # load) -- either way, not synthetic. The full raw_json is
        # deliberately left out of the exported row either way, same as the
        # original hand-built sample file: it's not needed to reclassify or
        # display a review, and keeps this file small and diffable.
        is_synthetic = review.raw_json == {"synthetic": True}
        return {
            "property_slug": review.property.slug,
            "external_id": review.external_id,
            "reviewer_name": review.reviewer_name,
            "reviewer_country": review.reviewer_country,
            "room_type": review.room_type,
            "stay_type": review.stay_type,
            "score": str(review.score),
            "review_date": review.review_date.isoformat(),
            "positive_text": review.positive_text,
            "negative_text": review.negative_text,
            "language": review.language,
            "synthetic": is_synthetic,
        }
