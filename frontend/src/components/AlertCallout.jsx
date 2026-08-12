import "./AlertCallout.css";
import { checkThresholds } from "../constants/thresholds";

export default function AlertCallout({ properties }) {
  const flagged = properties
    .map((p) => ({ property: p, flags: checkThresholds(p) }))
    .filter((p) => p.flags.length > 0);

  if (flagged.length === 0) return null;

  return (
    <div className="alert-callout" role="alert">
      <div className="alert-callout__title">
        <span className="alert-callout__icon" aria-hidden="true">
          ⚠
        </span>
        Needs attention this period
      </div>
      {flagged.map(({ property, flags }) =>
        flags.map((flag) => (
          <div className="alert-callout__item" key={`${property.property}-${flag.type}`}>
            <strong>{property.property_name}</strong> — {flag.message}
          </div>
        ))
      )}
    </div>
  );
}
