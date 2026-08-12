import { useEffect, useState } from "react";
import { api } from "../api/client";
import "./ReviewFeed.css";

const PAGE_SIZE = 20;

export default function ReviewFeed({ property, dateFrom, dateTo, topic, sentiment, search }) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ count: 0, results: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setPage(1);
  }, [property, dateFrom, dateTo, topic, sentiment, search]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .reviews({
        property,
        date_from: dateFrom,
        date_to: dateTo,
        topic,
        sentiment,
        search,
        page,
      })
      .then((res) => {
        if (!cancelled) setData(res);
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
  }, [property, dateFrom, dateTo, topic, sentiment, search, page]);

  const totalPages = Math.max(1, Math.ceil(data.count / PAGE_SIZE));

  return (
    <div className="review-feed">
      <div className="review-feed__header">
        <div className="review-feed__title">Reviews</div>
        <div className="review-feed__count">{loading ? "Loading…" : `${data.count} matching`}</div>
      </div>

      {error && <div className="review-feed__empty">Couldn't load reviews: {error}</div>}

      {!error && !loading && data.results.length === 0 && (
        <div className="review-feed__empty">No reviews match these filters.</div>
      )}

      <div className="review-feed__list">
        {data.results.map((r) => (
          <div className="review-card" key={r.id}>
            <div className="review-card__top">
              <span className="review-card__meta">
                <strong>{r.reviewer_name || "Anonymous"}</strong>
                {r.reviewer_country ? ` · ${r.reviewer_country}` : ""} · {r.property.name} ·{" "}
                {r.review_date}
                {r.room_type ? ` · ${r.room_type}` : ""}
              </span>
              <span className="review-card__score">{Number(r.score).toFixed(1)}</span>
            </div>
            {r.positive_text && <div className="review-card__text positive">{r.positive_text}</div>}
            {r.negative_text && <div className="review-card__text negative">{r.negative_text}</div>}
            {r.topic_mentions.length > 0 && (
              <div className="review-card__topics">
                {r.topic_mentions.map((m, i) => (
                  <span className={`review-card__topic-tag ${m.polarity}`} key={i}>
                    {m.topic_name}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {data.count > PAGE_SIZE && (
        <div className="review-feed__pagination">
          <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
            ← Previous
          </button>
          <span>
            Page {page} of {totalPages}
          </span>
          <button type="button" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
            Next →
          </button>
        </div>
      )}
    </div>
  );
}
