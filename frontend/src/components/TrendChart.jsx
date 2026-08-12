import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import "./TrendChart.css";

function formatWeek(weekStart) {
  const d = new Date(weekStart);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip__title">Week of {formatWeek(label)}</div>
      {payload.map((entry) => (
        <div className="chart-tooltip__row" key={entry.dataKey}>
          <span className="chart-tooltip__swatch" style={{ background: entry.fill }} />
          {entry.name}: {entry.value}
        </div>
      ))}
    </div>
  );
}

export default function TrendChart({ weeks }) {
  const hasData = weeks && weeks.length > 0;

  return (
    <div className="chart-card">
      <div className="chart-card__title">Review volume trend</div>
      <div className="chart-card__hint">Positive vs. negative mentions per week (Monday-start weeks)</div>
      {!hasData ? (
        <div className="chart-card__empty">No reviews in this date range.</div>
      ) : (
        <ResponsiveContainer width="100%" height={280}>
          <ComposedChart data={weeks} barGap={2} margin={{ top: 4, right: 8, left: -8, bottom: 0 }}>
            <CartesianGrid stroke="var(--gridline)" vertical={false} />
            <XAxis
              dataKey="week_start"
              tickFormatter={formatWeek}
              tick={{ fill: "var(--text-muted)", fontSize: 12 }}
              axisLine={{ stroke: "var(--axis)" }}
              tickLine={false}
            />
            <YAxis
              tick={{ fill: "var(--text-muted)", fontSize: 12 }}
              axisLine={false}
              tickLine={false}
              allowDecimals={false}
            />
            <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--gridline)", opacity: 0.4 }} />
            <Legend
              wrapperStyle={{ fontSize: 13, color: "var(--text-secondary)" }}
              iconType="circle"
              iconSize={8}
            />
            <Bar dataKey="positive_count" name="Positive" fill="var(--series-1)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="negative_count" name="Negative" fill="var(--series-6)" radius={[4, 4, 0, 0]} />
          </ComposedChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
