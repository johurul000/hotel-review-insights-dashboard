// Threshold-based alert thresholds (client-requested KPI #2, see PROGRESS.md
// "Additional KPIs decided"). Not user-configurable in v1 by design decision.
//
// SCORE_DROP_POINTS: a 1.0-point week-over-week drop on Booking's 0-10 scale.
// Booking scores cluster tightly (most properties sit within a ~1-point band
// week to week), so a full point of movement is a real shift in guest
// experience, not sampling noise from a handful of reviews.
//
// NEGATIVE_SHARE: 40% of reviews mentioning a negative in the current period.
// In hospitality, a MINORITY of stays are expected to surface some gripe
// (room noise, a slow check-in) - that's normal texture, not a crisis. Once
// negative mentions cross two-in-five reviews, the pattern has moved from
// "isolated complaints" to "a trend ops should look into."
export const SCORE_DROP_POINTS = 1.0;
export const NEGATIVE_SHARE = 0.4;

export function checkThresholds({ current, delta }) {
  const flags = [];
  if (delta.avg_score !== null && delta.avg_score <= -SCORE_DROP_POINTS) {
    flags.push({
      type: "score_drop",
      severity: "serious",
      message: `Average rating dropped ${Math.abs(delta.avg_score).toFixed(1)} points vs. the previous period`,
    });
  }
  if (current.negative_share !== null && current.negative_share >= NEGATIVE_SHARE) {
    flags.push({
      type: "negative_spike",
      severity: "critical",
      message: `${Math.round(current.negative_share * 100)}% of reviews this period mention a negative`,
    });
  }
  return flags;
}
