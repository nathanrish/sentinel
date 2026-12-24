import { CircleCheck, CircleDashed, ClockAlert } from "lucide-react";

/** How each state of a source is named and marked. */
export const FRESHNESS = {
  fresh: { label: "Up to date", className: "text-ink", icon: CircleCheck },
  stale: { label: "Out of date", className: "text-warning", icon: ClockAlert },
  never_collected: { label: "Never collected", className: "text-warning", icon: CircleDashed },
};
