from django.db import migrations

PROPERTIES = [
    {
        "name": "Olympic Hotel Paddington",
        "slug": "olympic-hotel-paddington",
        "city": "Sydney",
        "booking_url": "https://www.booking.com/hotel/au/olympic-paddington.html",
    },
    {
        "name": "Potts Point",
        "slug": "potts-point",
        "city": "Sydney",
        "booking_url": "https://www.booking.com/hotel/au/venus-potts-point-sydney.html",
    },
    {
        "name": "Central Sydney",
        "slug": "central-sydney",
        "city": "Sydney",
        "booking_url": "https://www.booking.com/hotel/au/venus-surry-hills.html",
    },
    {
        "name": "Darling Harbour",
        "slug": "darling-harbour",
        "city": "Sydney",
        "booking_url": "https://www.booking.com/hotel/au/chateau-de-venus.html",
    },
]

# Keyword lists are filled in during Phase 3 (classification engine); seeded
# here with empty lists so the topic taxonomy exists from the start.
TOPICS = [
    {"name": "Cleanliness", "slug": "cleanliness"},
    {"name": "Check-in Experience", "slug": "check-in-experience"},
    {"name": "Staff & Service", "slug": "staff-service"},
    {"name": "Noise", "slug": "noise"},
    {"name": "Facilities", "slug": "facilities"},
    {"name": "Location", "slug": "location"},
    {"name": "Room Condition", "slug": "room-condition"},
    {"name": "Value for Money", "slug": "value-for-money"},
]


def seed_data(apps, schema_editor):
    Property = apps.get_model("reviews", "Property")
    Topic = apps.get_model("reviews", "Topic")

    for prop in PROPERTIES:
        Property.objects.get_or_create(slug=prop["slug"], defaults=prop)

    for topic in TOPICS:
        Topic.objects.get_or_create(slug=topic["slug"], defaults={**topic, "keywords": []})


def remove_seed_data(apps, schema_editor):
    Property = apps.get_model("reviews", "Property")
    Topic = apps.get_model("reviews", "Topic")

    Property.objects.filter(slug__in=[p["slug"] for p in PROPERTIES]).delete()
    Topic.objects.filter(slug__in=[t["slug"] for t in TOPICS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("reviews", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_data, remove_seed_data),
    ]
