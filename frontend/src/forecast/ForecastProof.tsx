import { Link } from "react-router";
import type { Forecast } from "../api/client";
import { week } from "./describe";

/** The way to what the forecast was made from, and to what was known then. */
export function ForecastProof({ forecast }: { forecast: Forecast }) {
  const about = <span className="sr-only">for {week(forecast)}</span>;
  return (
    <p className="flex flex-wrap gap-x-5 gap-y-1">
      <Link to={evidenceOf(forecast)} className="text-link-underlined">
        File behind it {about}
      </Link>
      <Link to={replayOf(forecast.issued_at)} className="text-link-underlined">
        What was known then {about}
      </Link>
    </p>
  );
}

export const evidenceOf = ({ id }: Forecast) => `/forecast/${id}/evidence`;
export const replayOf = (moment: string) => `/replay?at=${encodeURIComponent(moment)}`;
