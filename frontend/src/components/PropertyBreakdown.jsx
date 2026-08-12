import "./PropertyBreakdown.css";
import { checkThresholds } from "../constants/thresholds";

// "Needs attention" ranking (client-requested KPI #1): sort properties by
// negative-review share first (the clearest single signal of a recurring
// problem), then by average-score movement as a tiebreaker, so the property
// most worth a look sits at the top rather than making staff scan all four.
function rankProperties(properties) {
  return [...properties].sort((a, b) => {
    const shareA = a.current.negative_share ?? -1;
    const shareB = b.current.negative_share ?? -1;
    if (shareB !== shareA) return shareB - shareA;
    const deltaA = a.delta.avg_score ?? 0;
    const deltaB = b.delta.avg_score ?? 0;
    return deltaA - deltaB;
  });
}

export default function PropertyBreakdown({ properties }) {
  if (!properties || properties.length === 0) return null;
  const ranked = rankProperties(properties);

  return (
    <div className="property-breakdown">
      <div className="property-breakdown__title">Property breakdown</div>
      <div className="property-breakdown__hint">
        Ranked by negative-review share, worst first — the property at #1 is the one most worth a look.
      </div>
      <div className="property-breakdown__grid">
        {ranked.map((p, i) => {
          const flags = checkThresholds(p);
          const negPct = p.current.negative_share !== null ? Math.round(p.current.negative_share * 100) : null;
          const scoreDelta = p.delta.avg_score;
          return (
            <div className={`property-card${flags.length ? " is-flagged" : ""}`} key={p.property}>
              <div className="property-card__rank">#{i + 1}</div>
              <div className="property-card__name">{p.property_name}</div>
              {flags.length > 0 && <div className="property-card__badge">Needs attention</div>}
              <div className="property-card__row">
                <span>Avg score</span>
                <strong>{p.current.avg_score !== null ? p.current.avg_score.toFixed(2) : "—"}</strong>
              </div>
              <div className="property-card__row">
                <span>Reviews</span>
                <strong>{p.current.review_count}</strong>
              </div>
              <div className="property-card__row">
                <span>Negative share</span>
                <strong>{negPct !== null ? `${negPct}%` : "—"}</strong>
              </div>
              <div className="property-card__row">
                <span>Score vs. previous</span>
                <span className={`property-card__delta ${scoreDelta > 0 ? "is-up" : scoreDelta < 0 ? "is-down" : ""}`}>
                  {scoreDelta === null ? "—" : `${scoreDelta > 0 ? "+" : ""}${scoreDelta.toFixed(2)}`}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
