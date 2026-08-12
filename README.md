# Hotel Review Insights Dashboard

A tool that collects Booking.com guest reviews for four Sydney hotel
properties and turns them into a dashboard non-technical operations
staff can use to monitor sentiment, compare properties, and spot recurring
issues (cleanliness, noise, staff, etc.) without reading every review by
hand.

- **Olympic Hotel Paddington** — booking.com/hotel/au/olympic-paddington.html
- **Potts Point** — booking.com/hotel/au/venus-potts-point-sydney.html
- **Central Sydney** — booking.com/hotel/au/venus-surry-hills.html
- **Darling Harbour** — booking.com/hotel/au/chateau-de-venus.html

The bundled dataset (`backend/sample_data/sample_reviews.json`) is **451
real guest reviews actually scraped from these four live listings** — not
synthetic placeholder data.

## Contents

- [Architecture overview](#architecture-overview)
- [Setup](#setup)
- [Running it](#running-it)
- [Running the scraper](#running-the-scraper)
- [Review collection method](#review-collection-method)
- [Topic classification method](#topic-classification-method)
- [Dashboard features](#dashboard-features)
- [Testing](#testing)
- [Known limitations and assumptions](#known-limitations-and-assumptions)
- [Project structure](#project-structure)

## Architecture overview

```
Booking.com  →  Playwright scraper  →  Django + SQLite  →  DRF API  →  React dashboard
                (backend/scraper/)      (backend/reviews/)  (backend/api/)  (frontend/)
```

- **Backend**: Django 5 + Django REST Framework, SQLite. Two Django apps:
  `reviews` (data model, admin, the scraper's management commands, keyword
  classification) and `api` (read-only REST endpoints for the frontend).
  Django admin is enabled at `/admin/` as a free internal tool for browsing
  raw review/scrape-run data without touching the React UI.
- **Scraper**: a standalone `scraper/` package driven by Playwright
  (Chromium), invoked via a Django management command. Kept separate from
  the Django app code so it can be reused/tested independently.
- **Frontend**: React (Vite), a single dashboard page, calling the DRF API
  over plain `fetch`. No router — there's only one screen.
- **No hosted deployment** — this runs locally by design (two dev servers).
  See [Known limitations](#known-limitations-and-assumptions) for why, and
  what full containerization would look like if that's wanted later.

## Setup

**Prerequisites**: Python 3.10+, Node.js 18+ (built against Node 22), git.

```bash
git clone <repo-url> hotel-review-insights-dashboard
cd hotel-review-insights-dashboard

# --- Backend ---
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

# Playwright needs its own browser binary, separate from the pip package.
# Only required if you intend to run the scraper (not needed to run the
# dashboard against the bundled sample data).
playwright install chromium

cd backend
cp .env.example .env
```

Open `backend/.env` and replace `SECRET_KEY` with a real generated value —
don't ship the placeholder:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Paste the output into `.env` as `SECRET_KEY=...`. Nothing else in `.env`
needs changing for local use. **Never commit `.env`** — it's already
gitignored; `.env.example` is the template that *is* committed.

```bash
# Still inside backend/, with the venv active:
python manage.py migrate
```

This creates `db.sqlite3` and seeds the 4 properties and 8 operational
topics (with their keyword dictionaries) automatically via data migrations
— no separate seed command needed.

Load the bundled real review data:

```bash
python manage.py load_sample_data
python manage.py classify_reviews
```

(Optional) create an admin login if you want to browse `/admin/`:

```bash
python manage.py createsuperuser
```

```bash
# --- Frontend, in a second terminal ---
cd hotel-review-insights-dashboard/frontend
npm install
```

## Running it

Two terminals, both from the repo root:

```bash
# Terminal 1 — backend (http://localhost:8000)
source .venv/bin/activate
cd backend
python manage.py runserver

# Terminal 2 — frontend (http://localhost:5173)
cd frontend
npm run dev
```

Open **http://localhost:5173** — that's the dashboard. `http://localhost:8000/admin/`
is the Django admin (needs the `createsuperuser` step above);
`http://localhost:8000/api/` is the raw API if you want to inspect it
directly.

The frontend talks to the API at `http://localhost:8000/api` by default. To
point it elsewhere, set `VITE_API_BASE_URL` in a `frontend/.env` file.

## Running the scraper

```bash
cd backend
source ../.venv/bin/activate
python manage.py scrape_reviews                          # all 4 properties
python manage.py scrape_reviews --property=darling-harbour # just one
python manage.py scrape_reviews --headful                  # visible browser, for debugging
```

Property slugs: `olympic-hotel-paddington`, `potts-point`, `central-sydney`,
`darling-harbour`.

Each run creates a `ScrapeRun` record (visible in `/admin/`) with status
(`success`/`partial`/`failed`), how many reviews were found vs. actually
new, and an error message if something went wrong — check there first if a
scrape looks like it didn't pick up new reviews. Re-running is always safe:
already-seen reviews are recognized by content hash and skipped, so this
can be scheduled on a cron without creating duplicates:

```cron
0 */6 * * * cd /path/to/hotel-review-insights-dashboard/backend && ../.venv/bin/python manage.py scrape_reviews >> /var/log/review-scrape.log 2>&1
```

After scraping, run `python manage.py classify_reviews` to (re)generate
topic tags for any newly added reviews (safe to re-run — it's idempotent
and only adds new mentions).

### Refreshing the bundled sample data

`sample_data/sample_reviews.json` (see [Contents](#contents) note above) is
a point-in-time export, not something that updates itself. If you scrape
fresh reviews and want the bundled sample file to reflect them:

```bash
python manage.py export_sample_data --force
```

This writes the current database's reviews back out to
`sample_data/sample_reviews.json` in the same format `load_sample_data`
reads (`--force` is required to overwrite the existing file, since the
current one is real, git-tracked data — an accidental overwrite shouldn't
be one flag-less command away). Use `--path` to write somewhere else
instead, or `--property=<slug>` to export just one property. Verified to
round-trip losslessly: loading the current file into an empty database and
exporting it back out reproduces the exact same 451 rows.

## Review collection method

Booking.com has no public API for guest reviews, and does not allow this
kind of access via any partner program available to us, so this uses a
browser-automation approach instead — collecting only what's already
publicly visible on the listing pages, with no login or paywall bypass
involved.

**What it does, concretely:**

1. **Playwright drives a real, headless Chromium browser** to the property's
   reviews page — not a raw HTTP request. This matters: Booking.com sits
   behind an AWS WAF bot-detection layer, confirmed directly during
   development (a plain `curl` request returns a WAF challenge page, not
   real content). A genuine browser session gets past this reliably in
   testing; a bare HTTP client does not.
2. While the page loads, a network listener captures the JSON responses the
   page itself fetches internally (Booking's own private GraphQL API) —
   rather than scraping rendered HTML. This is both more reliable (a stable
   data shape vs. CSS selectors that shift with every redesign) and more
   respectful (fewer, smaller requests than a human clicking through
   pages). If nothing useful is captured for some reason, the code falls
   back to parsing the rendered page directly, so a change on Booking's end
   degrades the scraper rather than breaking it outright — though this path
   is currently untested against a live block, since none has occurred yet.
3. **Deduplication** is a SHA-256 hash of `(property, reviewer name, review
   date, positive text, negative text)`, enforced as a database uniqueness
   constraint — not reliant on Booking exposing a stable review ID, which
   it doesn't always do.
4. **Incremental updates**: reviews are fetched newest-first; the scraper
   stops paginating once it hits a run of already-known reviews, so
   scheduled re-runs only do the work of fetching what's actually new.
5. **Error handling**: each property is scraped independently (one failing
   doesn't stop the others), failed attempts retry up to 3 times with
   exponential backoff, and a detected CAPTCHA/WAF block aborts that
   property's run cleanly rather than hanging — all recorded in
   `ScrapeRun` for visibility.
6. **Rate limiting**: randomized 2–5 second delays between actions, so the
   scraper behaves closer to a human browsing than a script hammering the
   site. Optional proxy rotation exists as an env-driven, off-by-default
   setting (`SCRAPER_PROXIES` in `.env`, comma-separated proxy URLs) for
   if scaling this up ever needs it — not enabled for the current 4-property
   scope.

**Reliability, honestly assessed:** in every scrape run during development,
Playwright got past the WAF cleanly on all 4 properties and the internal
GraphQL capture worked as intended — no DOM-fallback or CAPTCHA-abort was
actually triggered. That's a good sign, but it's one environment on one set
of days, not a guarantee. Booking.com can and does change its anti-bot
posture; the fallback and retry logic exist specifically because this
*will* eventually get harder, not because it already has.

## Topic classification method

Keyword/rule-based, not an LLM or trained sentiment model. Each of the 8
topics (Cleanliness, Check-in Experience, Staff & Service, Noise,
Facilities, Location, Room Condition, Value for Money) has a keyword list
stored on the `Topic` model (editable via Django admin — no code deploy
needed to tune it). Matching is whole-word, case-insensitive, and treats
spaces/hyphens as interchangeable (`check-in` also matches `check in`).

The clever bit, such as it is: Booking.com already splits each review into
separate "what was good" and "what could be improved" text boxes. Rather
than running a separate sentiment model, this classifier matches keywords
against each box **separately** — a keyword hit in the positive box means a
positive mention of that topic, a hit in the negative box means negative.
Polarity comes from the guest's own structure, not an inference.

**Why this approach**: zero ongoing cost, deterministic (the same review
always classifies the same way, useful for a team that needs to trust and
explain the numbers), fully transparent (anyone can open `Topic.keywords`
in `/admin/` and see exactly why a review got tagged the way it did), and
needs no API key or external dependency.

**Known limitations**:
- Misses sarcasm and negation ("not dirty at all" still matches "dirty").
- Misses topics implied without a matching keyword.
- English-only keyword lists — on the real scraped dataset, reviews in
  other languages (Chinese, Spanish, Polish were present) generally
  produce zero topic matches rather than a wrong one. This is a known,
  accepted gap, not a silent bug — those reviews are still fully visible
  and readable in the Review feed, just untagged by topic.
- A minority of English reviews (about 6% in the current dataset) are short
  or generic enough to match no topic at all — expected behavior for
  something like "Great stay, thanks!", not a defect.

An LLM-based approach would handle sarcasm/negation/implied topics better,
at the cost of per-review API spend, non-determinism (the same review could
classify differently on a rerun), and being harder for non-technical staff
or an auditor to fully explain. Given the team using this dashboard isn't
technical and needs to trust the numbers, the deterministic tradeoff was
made deliberately, not out of unfamiliarity with the alternative.

## Dashboard features

- **Filters**: property, date range (This week / Last 4 weeks / Last 12
  weeks / All time / custom range), topic, sentiment, free-text search.
- **Stat cards**: total reviews, average score, negative-review share, each
  compared against the immediately preceding period of equal length.
- **Property breakdown**: all 4 properties ranked worst-first by
  negative-review share, so staff see which property needs a look without
  scanning every card.
- **Needs-attention alerts** *(added beyond the base spec — see rationale
  in `frontend/src/constants/thresholds.js`)*: a property is flagged when
  its average score drops **1.0+ points** week-over-week, or its
  negative-review share reaches **40%+** in the selected period. Flagged
  properties get a red banner at the top of the dashboard and a badge on
  their card. Not user-configurable in this version — the thresholds were
  chosen deliberately and are documented inline in that file.
- **Review volume trend**: weekly positive vs. negative review counts.
- **Topic breakdown**: all 8 topics with positive/negative mention counts
  and an auto-generated plain-language insight per topic (e.g. "Room
  Condition: mentioned positively in 126 reviews, negatively in 188 — more
  negative than positive mentions"). This directly implements the kind of
  insight the project brief asked for.
- **Review feed**: paginated, filterable, individual reviews with their
  matched topic tags — so any insight above can be drilled into the actual
  guest comments behind it, not taken on faith.

## Testing

```bash
cd backend
source ../.venv/bin/activate
python manage.py test
```

25 tests covering: keyword-matching edge cases (hyphen/space tolerance,
word-boundary false positives, case sensitivity), topic classification
against real seeded keyword data, the sample-data loader's idempotency, and
every API endpoint including the week-over-week comparison math (checked
against hand-computed fixture values).

## Known limitations and assumptions

- **No official Booking.com API access** — by design of the brief. This
  relies on browser automation against publicly visible pages, which is
  inherently less stable than a documented API and can be affected by
  Booking.com changing their site or bot-detection posture at any time.
- **Scraping and Booking.com's Terms of Service**: Booking.com's ToS
  generally restricts automated access. This implementation only reads
  data that's already publicly visible without login, doesn't bypass any
  paywall or authentication, and includes deliberate rate-limiting to
  avoid burdening their infrastructure — but it does not have Booking.com's
  permission, and that's a real consideration for how this is operated,
  not a solved problem. Recommend keeping scrape frequency modest (the
  cron example above suggests every 6 hours, not continuous polling).
- **No hosted deployment** — runs locally only, per project scope. The app
  is fully functional this way; containerizing it (Docker Compose) for
  easier reproducible setup was scoped but deprioritized in favor of
  getting a working demo in front of stakeholders first. Everything needed
  to add it later already exists (pinned dependencies, a single settings
  entrypoint, no host-specific paths).
- **SQLite, not Postgres** — appropriate for this scale (hundreds to low
  thousands of reviews, single-user local tool) and zero setup burden;
  would need revisiting for concurrent multi-user production use.
- **No authentication on the API or dashboard** — acceptable for a local
  internal tool with no sensitive data (reviews are already public), not
  acceptable if this were ever exposed beyond localhost.
- **Single currency of "recency"**: the scraper doesn't backfill a
  property's entire historical review archive by default — the
  stop-on-seen-streak logic is tuned for incremental updates, not full
  historical import. The bundled sample data (451 reviews) is what a
  from-scratch first run actually collected, which in practice was already
  a substantial multi-page history per property, not just a handful of
  recent reviews.

## Project structure

```
hotel-review-insights-dashboard/
  backend/
    config/                 # Django settings, urls
    reviews/                # data model, admin, classification, management commands
      models.py             # Property, Review, Topic, TopicMention, ScrapeRun
      classification.py     # keyword/rule-based topic + polarity matching
      management/commands/
        scrape_reviews.py
        classify_reviews.py
        load_sample_data.py
        export_sample_data.py
    api/                     # DRF serializers/views/urls
    scraper/                 # Playwright session, network capture, dedup
    sample_data/sample_reviews.json   # 451 real scraped reviews
    requirements.txt
    .env.example
  frontend/
    src/
      pages/Dashboard.jsx
      components/            # StatCard, PropertyBreakdown, AlertCallout,
                              # TrendChart, TopicBreakdown, ReviewFeed, Filters
      constants/thresholds.js
      api/client.js
  PROGRESS.md                 # build log / architecture decisions, dev reference
  README.md                   # this file
```

`PROGRESS.md` is a development log, not user documentation — it's kept for
build-history context and isn't required reading to run or use the app.
