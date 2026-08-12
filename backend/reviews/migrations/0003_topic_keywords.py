from django.db import migrations

# Keyword dictionaries for the rule-based classification engine (Phase 3).
# Matching is case-insensitive and tolerant of "check-in" vs "check in"
# (see reviews/classification.py), so phrases only need one canonical form
# here; separate forms (e.g. "checkin" with no separator) are listed
# explicitly where guests are likely to type them that way.
KEYWORDS = {
    "cleanliness": [
        "clean", "cleanliness", "spotless", "tidy", "hygiene", "hygienic",
        "dirty", "dirt", "dusty", "dust", "stain", "stained", "grime",
        "grimy", "mould", "mold", "mouldy", "moldy", "smell", "smelly",
        "odour", "odor", "unclean", "filthy", "sanitised", "sanitized",
        "cockroach", "insect", "bedbug", "bed bug",
    ],
    "check-in-experience": [
        "check-in", "checkin", "check-out", "checkout", "early check-in",
        "late check-in", "front desk", "reception", "arrival", "key card",
        "keycard", "queue", "waiting time",
    ],
    "staff-service": [
        "staff", "service", "friendly", "helpful", "unhelpful", "rude",
        "welcoming", "attentive", "professional", "unprofessional",
        "receptionist", "manager", "housekeeping", "accommodating",
        "courteous", "hospitality", "customer service",
    ],
    "noise": [
        "noise", "noisy", "loud", "quiet", "silence", "soundproof",
        "soundproofing", "thin walls", "traffic noise", "street noise",
        "party noise", "construction noise", "echo",
    ],
    "facilities": [
        "pool", "gym", "wifi", "wi-fi", "internet", "parking", "elevator",
        "lift", "air conditioning", "aircon", "air-con", "heating",
        "breakfast", "restaurant", "bar", "spa", "kitchen", "kitchenette",
        "laundry", "facilities", "amenities", "television", "fridge",
        "minibar", "coffee machine", "tea/coffee",
    ],
    "location": [
        "location", "located", "close to", "nearby", "walking distance",
        "central", "convenient", "transport", "train station", "bus stop",
        "station", "city centre", "city center", "views", "view",
        "neighbourhood", "neighborhood",
    ],
    "room-condition": [
        "room", "bed", "mattress", "pillow", "linen", "bathroom", "shower",
        "toilet", "furniture", "curtains", "window", "spacious",
        "small room", "tiny room", "outdated", "renovated", "maintained",
        "broken", "damaged", "leak", "hot water", "cold water", "closet",
        "wardrobe",
    ],
    "value-for-money": [
        "value for money", "value", "price", "prices", "expensive",
        "cheap", "affordable", "overpriced", "worth it", "worth the money",
        "money", "cost", "rate", "rates", "budget", "pricey",
        "reasonable price",
    ],
}


def set_keywords(apps, schema_editor):
    Topic = apps.get_model("reviews", "Topic")
    for slug, keywords in KEYWORDS.items():
        Topic.objects.filter(slug=slug).update(keywords=keywords)


def clear_keywords(apps, schema_editor):
    Topic = apps.get_model("reviews", "Topic")
    Topic.objects.filter(slug__in=KEYWORDS.keys()).update(keywords=[])


class Migration(migrations.Migration):

    dependencies = [
        ("reviews", "0002_seed_data"),
    ]

    operations = [
        migrations.RunPython(set_keywords, clear_keywords),
    ]
