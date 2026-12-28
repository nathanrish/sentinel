import {
  CircleCheck,
  CircleSlash,
  EyeOff,
  Hourglass,
  type LucideIcon,
  TriangleAlert,
} from "lucide-react";
import type { Experiment, ExperimentRun } from "../api/client";
import { formatDecimal } from "../format";

interface Verdict {
  label: string;
  icon: LucideIcon;
  colour: string;
}

const VERDICTS: Record<ExperimentRun["verdict"], Verdict> = {
  accepted: { label: "Better than the baseline", icon: CircleCheck, colour: "text-link" },
  not_better: {
    label: "Rejected: not proven better than the baseline",
    icon: CircleSlash,
    colour: "text-muted",
  },
  leakage: {
    label: "Refused: it would have seen the future",
    icon: EyeOff,
    colour: "text-warning",
  },
  broken: { label: "The program failed", icon: TriangleAlert, colour: "text-warning" },
};
const UNFINISHED: Verdict = { label: "Unfinished", icon: Hourglass, colour: "text-muted" };

/** The first run is the result. Later ones only repeat it. */
export const resultOf = ({ runs }: Pick<Experiment, "runs">): ExperimentRun | undefined =>
  runs.find(({ number }) => number === 1);

export function verdictOf(run: ExperimentRun | undefined): Verdict {
  return run ? VERDICTS[run.verdict] : UNFINISHED;
}

const METRICS: Record<string, string> = { log_loss: "Log loss", brier: "Brier score" };
export const metricName = (metric: string) => METRICS[metric] ?? metric;

/** Scores of rare events differ only in the fourth or fifth decimal. */
export const formatScore = (value: number | undefined) => formatDecimal(value, 5);

export interface Gain {
  value: number;
  lower: number;
  upper: number;
}

/** How much better than the baseline, if the program answered at all. */
export function gainOf(run: ExperimentRun | undefined): Gain | undefined {
  const { gain, gain_lower, gain_upper } = run?.metrics ?? {};
  return gain === undefined || gain_lower === undefined || gain_upper === undefined
    ? undefined
    : { value: gain, lower: gain_lower, upper: gain_upper };
}

export const describeGain = ({ value, lower, upper }: Gain) =>
  `${formatScore(value)} (${formatScore(lower)} to ${formatScore(upper)})`;
