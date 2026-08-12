import { useEffect, useMemo, useState } from "react";
import { api } from "../api/client";
import Filters, { presetToRange } from "../components/Filters";
import StatCardRow from "../components/StatCard";
import AlertCallout from "../components/AlertCallout";
import PropertyBreakdown from "../components/PropertyBreakdown";
import TrendChart from "../components/TrendChart";
import TopicBreakdown from "../components/TopicBreakdown";
import ReviewFeed from "../components/ReviewFeed";
import "./Dashboard.css";

export default function Dashboard() {
  const [properties, setProperties] = useState([]);
  const [topicsList, setTopicsList] = useState([]);

  const [property, setProperty] = useState("");
  const [datePreset, setDatePreset] = useState("this-week");
  const [{ dateFrom, dateTo }, setDateRange] = useState({ dateFrom: "", dateTo: "" });

  const [topic, setTopic] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [search, setSearch] = useState("");

  const [summary, setSummary] = useState(null);
  const [trends, setTrends] = useState(null);
  const [topicStats, setTopicStats] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  // Static reference data: property list + the full topic taxonomy (pulled
  // from stats/topics since there's no dedicated /api/topics/ endpoint).
  useEffect(() => {
    api.properties().then(setProperties).catch((err) => setError(err.message));
    api
      .statsTopics({})
      .then((res) => setTopicsList(res.topics.map((t) => ({ slug: t.topic, name: t.topic_name }))))
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    const range = presetToRange(datePreset);
    if (range) setDateRange(range);
  }, [datePreset]);

  function handleCustomDateChange(from, to) {
    setDateRange({ dateFrom: from, dateTo: to });
  }

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([
      api.statsSummary({ property, date_from: dateFrom, date_to: dateTo }),
      api.statsTrends({ property, date_from: dateFrom, date_to: dateTo }),
      api.statsTopics({ property }),
    ])
      .then(([summaryRes, trendsRes, topicsRes]) => {
        if (cancelled) return;
        setSummary(summaryRes);
        setTrends(trendsRes);
        setTopicStats(topicsRes);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [property, dateFrom, dateTo]);

  const dateRangeLabel = useMemo(() => {
    if (!summary) return "";
    // "All time" is implemented as a 2000-01-01 lower bound so the API query
    // logic doesn't need a separate unbounded case, but that sentinel date
    // shouldn't leak into what non-technical staff see in the header.
    if (datePreset === "all-time") return "all time";
    const { start, end } = summary.date_range;
    return `${start} to ${end}`;
  }, [summary, datePreset]);

  return (
    <div className="dashboard">
      <div className="dashboard__header">
        <h1 className="dashboard__title">Azzurro Hotels — Review Intelligence</h1>
        <p className="dashboard__subtitle">
          {summary ? `Showing ${dateRangeLabel}` : "Loading…"} across {properties.length || 4} Sydney
          properties
        </p>
      </div>

      <Filters
        properties={properties}
        property={property}
        onPropertyChange={setProperty}
        datePreset={datePreset}
        onDatePresetChange={setDatePreset}
        dateFrom={dateFrom}
        dateTo={dateTo}
        onCustomDateChange={handleCustomDateChange}
        topic={topic}
        topics={topicsList}
        onTopicChange={setTopic}
        sentiment={sentiment}
        onSentimentChange={setSentiment}
        search={search}
        onSearchChange={setSearch}
        showReviewFilters
      />

      {error && <div className="dashboard__error">Something went wrong: {error}</div>}

      {loading && !summary && <div className="dashboard__loading">Loading dashboard…</div>}

      {summary && (
        <>
          {!property && summary.properties.length > 0 && <AlertCallout properties={summary.properties} />}

          <StatCardRow overall={summary.overall} />

          {!property && <PropertyBreakdown properties={summary.properties} />}

          <div className="dashboard__charts">
            {trends && <TrendChart weeks={trends.weeks} />}
            {topicStats && <TopicBreakdown topics={topicStats.topics} totalReviews={topicStats.total_reviews} />}
          </div>
        </>
      )}

      <ReviewFeed
        property={property}
        dateFrom={dateFrom}
        dateTo={dateTo}
        topic={topic}
        sentiment={sentiment}
        search={search}
      />
    </div>
  );
}
