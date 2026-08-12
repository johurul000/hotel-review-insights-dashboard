import datetime
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction

from reviews.models import Property, Review
from scraper.dedupe import compute_content_hash

DEFAULT_PATH = Path(settings.BASE_DIR) / "sample_data" / "sample_reviews.json"


class Command(BaseCommand):
    help = (
        "Load bundled sample reviews so the app has a fully populated, "
        "classifiable dataset without needing to run the live scraper. Run "
        "`classify_reviews` afterwards to generate topic mentions."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            default=str(DEFAULT_PATH),
            help=f"Path to the sample data JSON file (default: {DEFAULT_PATH}).",
        )

    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.exists():
            raise CommandError(f"Sample data file not found: {path}")

        with open(path, encoding="utf-8") as f:
            rows = json.load(f)

        properties = {p.slug: p for p in Property.objects.all()}

        created = 0
        skipped_duplicate = 0
        skipped_unknown_property = 0

        for row in rows:
            prop = properties.get(row["property_slug"])
            if prop is None:
                skipped_unknown_property += 1
                continue

            review_date = datetime.date.fromisoformat(row["review_date"])
            content_hash = compute_content_hash(
                prop.slug,
                row["reviewer_name"],
                review_date,
                row["positive_text"],
                row["negative_text"],
            )
            raw_json = {"synthetic": True} if row.get("synthetic") else None

            try:
                with transaction.atomic():
                    Review.objects.create(
                        property=prop,
                        external_id=row.get("external_id", ""),
                        content_hash=content_hash,
                        reviewer_name=row.get("reviewer_name", ""),
                        reviewer_country=row.get("reviewer_country", ""),
                        room_type=row.get("room_type", ""),
                        stay_type=row.get("stay_type", ""),
                        score=row["score"],
                        review_date=review_date,
                        positive_text=row.get("positive_text", ""),
                        negative_text=row.get("negative_text", ""),
                        language=row.get("language", ""),
                        raw_json=raw_json,
                    )
            except IntegrityError:
                skipped_duplicate += 1
                continue
            created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded {created} reviews from {path} "
                f"(skipped {skipped_duplicate} duplicates, "
                f"{skipped_unknown_property} unknown properties)."
            )
        )
        if created:
            self.stdout.write("Run `python manage.py classify_reviews` next to populate topic mentions.")
