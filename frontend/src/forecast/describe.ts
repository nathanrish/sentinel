import type { Forecast } from "../api/client";
import { formatDate } from "../format";

export const week = ({ week_start, week_end }: Forecast) =>
  `${formatDate(week_start)} to ${formatDate(week_end)}`;

export function result({ outcome }: Forecast): string {
  if (!outcome) {
    return "Awaiting the result";
  }
  return outcome.within_interval ? "Inside the range" : "Outside the range";
}
