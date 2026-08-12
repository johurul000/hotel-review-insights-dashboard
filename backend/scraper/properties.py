"""Property lookup for the scraper.

The 4 properties (name/slug/booking_url) are seeded into the DB by the
reviews app's data migration, which is the single source of truth. This
module is just a thin query helper so the rest of the scraper package
doesn't need to import Django models directly in more than one place.
"""

from reviews.models import Property


def get_properties(slug=None):
    """Return the list of properties to scrape, or a single-item list if
    `slug` is given. Empty list if the slug doesn't match anything."""
    qs = Property.objects.all().order_by("name")
    if slug:
        qs = qs.filter(slug=slug)
    return list(qs)
