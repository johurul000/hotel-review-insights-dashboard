import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";
import "./TrendChart.css";
import "./TopicBreakdown.css";

function ChartTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) return null;
  const d = payload[0].payload;
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip__title">{d.topic_name}</div>
      <div className="chart-tooltip__row">
        <span className="chart-tooltip__swatch" style={{ background: "var(--series-1)" }} />
        Positive: {d.positive_count} ({Math.round(d.positive_share * 100)}%)
      </div>
      <div className="chart-tooltip__row">
        <span className="chart-tooltip__swatch" style={{ background: "var(--series-6)" }} />
        Negative: {d.negative_count} ({Math.round(d.negative_share * 100)}%)
      </div>
    </div>
  );
}

export default function TopicBreakdown({ topics, totalReviews }) {
  const hasData = topics && topics.length > 0 && totalReviews > 0;
  const sorted = hasData
    ? [...topics].sort((a, b) => (b.negative_share ?? 0) - (a.negative_share ?? 0))
    : [];
  const chartData = sorted.map((t) => ({
    ...t,
    positive_share_pct: Math.round((t.positive_share ?? 0) * 100),
    negative_share_neg: -Math.round((t.negative_share ?? 0) * 100),
  }));

  return (
    <div className="chart-card">
      <div className="chart-card__title">Topic breakdown</div>
      <div className="chart-card__hint">
        All-time share of reviews mentioning each topic, positively or negatively (not scoped to the date filter above)
      </div>
      {!hasData ? (
        <div className="chart-card__empty">No classified reviews yet.</div>
      ) : (
        <div className="topic-breakdown">
          <ResponsiveContainer width="100%" height={Math.max(220, chartData.length * 36)}>
            <BarChart
              data={chartData}
              layout="vertical"
              margin={{ top: 4, right: 16, left: 0, bottom: 0 }}
            >
              <CartesianGrid stroke="var(--gridline)" horizontal={false} />
              <XAxis
                type="number"
                tick={{ fill: "var(--text-muted)", fontSize: 12 }}
                axisLine={{ stroke: "var(--axis)" }}
                tickLine={false}
                tickFormatter={(v) => `${Math.abs(v)}%`}
              />
              <YAxis
                dataKey="topic_name"
                type="category"
                width={110}
                tick={{ fill: "var(--text-secondary)", fontSize: 12.5 }}
                axisLine={false}
                tickLine={false}
              />
              <ReferenceLine x={0} stroke="var(--axis)" />
              <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--gridline)", opacity: 0.4 }} />
              <Bar dataKey="negative_share_neg" name="Negative" fill="var(--series-6)" radius={[4, 0, 0, 4]} />
              <Bar dataKey="positive_share_pct" name="Positive" fill="var(--series-1)" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>

          <ul className="topic-insights">
            {sorted.map((t) => {
              const concerning = t.negative_count > t.positive_count;
              return (
                <li className={`topic-insight${concerning ? " is-concerning" : ""}`} key={t.topic}>
                  <strong>{t.topic_name}</strong>: mentioned positively in {t.positive_count} reviews,
                  negatively in {t.negative_count}
                  {concerning ? " — more negative than positive mentions" : ""}.
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
}
