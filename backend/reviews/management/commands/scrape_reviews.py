import os
import time
import traceback

# Playwright's sync API drives its event loop via greenlet on the calling
# thread, which makes Django's async-context check false-positive on
# ordinary synchronous ORM calls made while a BrowserSession is open (raises
# "You cannot call this from an async context"). This is Django's documented
# escape hatch for that exact situation; nothing here actually runs async.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

from django.core.management.base import BaseCommand
from django.db import IntegrityError
from django.utils import timezone

from reviews.models import Review, ScrapeRun
from scraper import dedupe
from scraper import properties as scraper_properties
from scraper.browser import BrowserSession
from scraper.capture import BlockedError, iter_review_pages

MAX_ATTEMPTS = 3
BACKOFF_BASE_SECONDS = 5


class Command(BaseCommand):
    help = "Scrape Booking.com guest reviews for one or all Azzurro properties."

    def add_arguments(self, parser):
        parser.add_argument(
            "--property",
            dest="property_slug",
            default=None,
            help="Slug of a single property to scrape (default: all).",
        )
        parser.add_argument(
            "--headful",
            action="store_true",
            help="Run the browser with a visible window (debugging).",
        )

    def handle(self, *args, **options):
        target_properties = scraper_properties.get_properties(options["property_slug"])
        if not target_properties:
            self.stderr.write(self.style.ERROR("No matching property found."))
            return

        for prop in target_properties:
            self._scrape_property(prop, headless=not options["headful"])

    def _scrape_property(self, prop, headless):
        run = ScrapeRun.objects.create(property=prop, status=ScrapeRun.RUNNING)
        self.stdout.write(f"[{prop.slug}] starting scrape run #{run.id}")

        reviews_found = 0
        reviews_new = 0
        error_message = ""
        status = ScrapeRun.FAILED

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                reviews_found, reviews_new, blocked_message = self._attempt(prop, headless)
            except Exception as exc:
                error_message = f"{exc}\n{traceback.format_exc()}"
                self.stdout.write(
                    self.style.WARNING(f"[{prop.slug}] attempt {attempt}/{MAX_ATTEMPTS} failed: {exc}")
                )
                if attempt < MAX_ATTEMPTS:
                    time.sleep(BACKOFF_BASE_SECONDS * (2 ** (attempt - 1)))
                    continue
                status = ScrapeRun.FAILED
                break
            else:
                if blocked_message:
                    error_message = blocked_message
                    status = ScrapeRun.PARTIAL if reviews_new else ScrapeRun.FAILED
                    self.stdout.write(self.style.WARNING(f"[{prop.slug}] {blocked_message}"))
                else:
                    status = ScrapeRun.SUCCESS
                    error_message = ""
                break  # success, or a clean WAF abort: retrying won't help either way

        run.finished_at = timezone.now()
        run.status = status
        run.reviews_found = reviews_found
        run.reviews_new = reviews_new
        run.error_message = error_message
        run.save()

        self.stdout.write(
            f"[{prop.slug}] run #{run.id} finished: {status} "
            f"(found={reviews_found}, new={reviews_new})"
        )

    def _attempt(self, prop, headless):
        """One browser session against one property. Returns
        (reviews_found, reviews_new, blocked_message_or_None). Non-WAF
        exceptions propagate for the caller's retry/backoff loop."""
        reviews_found = 0
        reviews_new = 0
        seen_streak = 0
        blocked_message = None

        with BrowserSession(headless=headless) as session:
            try:
                for page_reviews in iter_review_pages(session.page, prop.booking_url):
                    hashes = [
                        dedupe.compute_content_hash(
                            prop.slug,
                            r["reviewer_name"],
                            r["review_date"],
                            r["positive_text"],
                            r["negative_text"],
                        )
                        for r in page_reviews
                    ]
                    existing = dedupe.existing_hashes(prop, set(hashes))

                    stop = False
                    for r, content_hash in zip(page_reviews, hashes):
                        reviews_found += 1
                        if content_hash in existing:
                            seen_streak += 1
                            if seen_streak >= dedupe.SEEN_STREAK_THRESHOLD:
                                stop = True
                                break
                            continue

                        seen_streak = 0
                        try:
                            Review.objects.create(
                                property=prop,
                                external_id=r["external_id"],
                                content_hash=content_hash,
                                reviewer_name=r["reviewer_name"],
                                reviewer_country=r["reviewer_country"],
                                room_type=r["room_type"],
                                stay_type=r["stay_type"],
                                score=r["score"],
                                review_date=r["review_date"],
                                positive_text=r["positive_text"],
                                negative_text=r["negative_text"],
                                language=r["language"],
                                raw_json=r["raw_json"],
                            )
                        except IntegrityError:
                            continue
                        reviews_new += 1

                    if stop:
                        break
            except BlockedError as exc:
                blocked_message = str(exc)

        return reviews_found, reviews_new, blocked_message
