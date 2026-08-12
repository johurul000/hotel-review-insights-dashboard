import "./StatCard.css";

function formatDelta(delta, format) {
  if (delta === null || delta === undefined) return null;
  const sign = delta > 0 ? "+" : "";
  if (format === "percent-points") {
    return `${sign}${Math.round(delta * 100)} pts`;
  }
  if (format === "points") {
    return `${sign}${delta.toFixed(2)}`;
  }
  return `${sign}${delta}`;
}

export function StatCard({ label, value, sub, delta, deltaFormat = "points", goodDirection = "up" }) {
  let direction = "flat";
  if (delta !== null && delta !== undefined && delta !== 0) {
    const isUp = delta > 0;
    const isGood = goodDirection === "up" ? isUp : !isUp;
    direction = isGood ? "is-up" : "is-down";
  }
  const arrow = delta > 0 ? "↑" : delta < 0 ? "↓" : "→";
  const deltaText = formatDelta(delta, deltaFormat);

  return (
    <div className="stat-card">
      <div className="stat-card__label">{label}</div>
      <div className="stat-card__value">{value}</div>
      {deltaText !== null && (
        <div className={`stat-card__delta ${direction}`}>
          {arrow} {deltaText} vs. previous period
        </div>
      )}
      {sub && <div className="stat-card__sub">{sub}</div>}
    </div>
  );
}

export default function StatCardRow({ overall }) {
  if (!overall) return null;
  const { current, previous, delta } = overall;

  return (
    <div className="stat-card-row">
      <StatCard
        label="Total reviews"
        value={current.review_count}
        sub={`${previous.review_count} in previous period`}
        delta={delta.review_count}
        deltaFormat="count"
        goodDirection="up"
      />
      <StatCard
        label="Average score"
        value={current.avg_score !== null ? current.avg_score.toFixed(2) : "—"}
        sub="out of 10"
        delta={delta.avg_score}
        deltaFormat="points"
        goodDirection="up"
      />
      <StatCard
        label="Negative review share"
        value={current.negative_share !== null ? `${Math.round(current.negative_share * 100)}%` : "—"}
        sub={`${current.negative_count} reviews mention a negative`}
        delta={delta.negative_share}
        deltaFormat="percent-points"
        goodDirection="down"
      />
    </div>
  );
}
