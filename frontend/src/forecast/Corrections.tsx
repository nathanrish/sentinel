import type { Forecast } from "../api/client";
import { formatDate } from "../format";

export function Corrections({ forecast }: { forecast: Forecast }) {
  return forecast.corrections.map((correction) => (
    <p key={correction.recorded_at} className="mt-2">
      <span className="font-semibold text-warning">
        Correction, {formatDate(correction.recorded_at)}:
      </span>{" "}
      {correction.explanation}
    </p>
  ));
}
