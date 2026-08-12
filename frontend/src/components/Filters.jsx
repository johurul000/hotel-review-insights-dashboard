import "./Filters.css";

const DATE_PRESETS = [
  { key: "this-week", label: "This week" },
  { key: "4-weeks", label: "Last 4 weeks" },
  { key: "12-weeks", label: "Last 12 weeks" },
  { key: "all-time", label: "All time" },
  { key: "custom", label: "Custom" },
];

function isoDate(d) {
  return d.toISOString().slice(0, 10);
}

export function presetToRange(presetKey) {
  const today = new Date();
  if (presetKey === "this-week") {
    // Trailing 7 days, matching the stats endpoints' own "this week vs last
    // week" default exactly (see api/views.py _current_and_previous_range)
    // so the review feed below stays in sync with the stat cards above it
    // instead of silently showing all-time results.
    const from = new Date(today);
    from.setDate(from.getDate() - 6);
    return { dateFrom: isoDate(from), dateTo: isoDate(today) };
  }
  if (presetKey === "4-weeks") {
    const from = new Date(today);
    from.setDate(from.getDate() - 7 * 4);
    return { dateFrom: isoDate(from), dateTo: isoDate(today) };
  }
  if (presetKey === "12-weeks") {
    const from = new Date(today);
    from.setDate(from.getDate() - 7 * 12);
    return { dateFrom: isoDate(from), dateTo: isoDate(today) };
  }
  if (presetKey === "all-time") {
    return { dateFrom: "2000-01-01", dateTo: isoDate(today) };
  }
  return null;
}

export default function Filters({
  properties,
  property,
  onPropertyChange,
  datePreset,
  onDatePresetChange,
  dateFrom,
  dateTo,
  onCustomDateChange,
  topic,
  topics,
  onTopicChange,
  sentiment,
  onSentimentChange,
  search,
  onSearchChange,
  showReviewFilters = false,
}) {
  return (
    <div className="filters">
      <div className="filters__field">
        <label htmlFor="filter-property">Property</label>
        <select
          id="filter-property"
          value={property}
          onChange={(e) => onPropertyChange(e.target.value)}
        >
          <option value="">All properties</option>
          {properties.map((p) => (
            <option key={p.slug} value={p.slug}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      <div className="filters__field">
        <label>Date range</label>
        <div className="filters__presets">
          {DATE_PRESETS.filter((p) => p.key !== "custom").map((p) => (
            <button
              key={p.key}
              type="button"
              className={`filters__preset-btn${datePreset === p.key ? " is-active" : ""}`}
              onClick={() => onDatePresetChange(p.key)}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {datePreset === "custom" && (
        <>
          <div className="filters__field">
            <label htmlFor="filter-date-from">From</label>
            <input
              id="filter-date-from"
              type="date"
              value={dateFrom}
              onChange={(e) => onCustomDateChange(e.target.value, dateTo)}
            />
          </div>
          <div className="filters__field">
            <label htmlFor="filter-date-to">To</label>
            <input
              id="filter-date-to"
              type="date"
              value={dateTo}
              onChange={(e) => onCustomDateChange(dateFrom, e.target.value)}
            />
          </div>
        </>
      )}
      {datePreset !== "custom" && (
        <div className="filters__field">
          <label>&nbsp;</label>
          <button
            type="button"
            className="filters__preset-btn"
            onClick={() => onDatePresetChange("custom")}
          >
            Custom range…
          </button>
        </div>
      )}

      {showReviewFilters && (
        <>
          <div className="filters__field">
            <label htmlFor="filter-topic">Topic</label>
            <select
              id="filter-topic"
              value={topic}
              onChange={(e) => onTopicChange(e.target.value)}
            >
              <option value="">All topics</option>
              {topics.map((t) => (
                <option key={t.slug} value={t.slug}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>

          <div className="filters__field">
            <label htmlFor="filter-sentiment">Sentiment</label>
            <select
              id="filter-sentiment"
              value={sentiment}
              onChange={(e) => onSentimentChange(e.target.value)}
            >
              <option value="">All</option>
              <option value="positive">Positive</option>
              <option value="negative">Negative</option>
            </select>
          </div>

          <div className="filters__field">
            <label htmlFor="filter-search">Search</label>
            <input
              id="filter-search"
              type="search"
              placeholder="Search reviews or guest name…"
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
            />
          </div>
        </>
      )}
    </div>
  );
}
