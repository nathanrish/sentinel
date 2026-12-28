import {
  CircleCheck,
  CircleQuestionMark,
  Clock,
  type LucideIcon,
  TriangleAlert,
} from "lucide-react";
import type { MigrationStep, YearMargin } from "../api/client";

export const VERDICTS: Record<
  MigrationStep["verdict"],
  { label: string; icon: LucideIcon; colour: string; bar: string }
> = {
  too_late: {
    label: "Late in every case",
    icon: TriangleAlert,
    colour: "text-critical",
    bar: "bg-critical",
  },
  depends: {
    label: "Depends on the assumptions",
    icon: Clock,
    colour: "text-warning",
    bar: "bg-warning",
  },
  unknown: {
    label: "Unknown",
    icon: CircleQuestionMark,
    colour: "text-muted",
    bar: "bg-muted",
  },
  in_time: {
    label: "In time, if the assumptions hold",
    icon: CircleCheck,
    colour: "text-link",
    bar: "bg-volume",
  },
};

const number = (value: number) => String(Math.round(Math.abs(value) * 10) / 10);
const years = (value: number) => `${number(value)} ${number(value) === "1" ? "year" : "years"}`;

/** How long there is to begin the move: a range, never a date. */
export function describeMargin(margin: YearMargin | null): string {
  if (margin === null) {
    return "Nobody entered all the years that it needs";
  }
  const { low, high } = margin;
  if (high < 0) {
    return low === high
      ? `The move should have begun ${years(low)} ago`
      : `The move should have begun ${number(high)} to ${years(low)} ago`;
  }
  if (low < 0) {
    return `From ${years(low)} too late to ${years(high)} left to begin`;
  }
  return low === high
    ? `${years(low)} left to begin`
    : `${number(low)} to ${years(high)} left to begin`;
}
