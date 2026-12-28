import { TriangleAlert } from "lucide-react";
import type { Experiment } from "../api/client";
import { ChartPanel, DataTable, Panel, type TableData } from "../components/Panel";
import { formatTime } from "../format";
import {
  describeGain,
  formatScore,
  type Gain,
  gainOf,
  metricName,
  resultOf,
  verdictOf,
} from "./experiment";

const TITLE = "Comparison";

/** Experiments beside each other. They share a scale only if their scores can be compared. */
export function Comparison({ experiments }: { experiments: Experiment[] }) {
  const [first] = experiments;
  const table = tableOf(experiments);
  if (!first || experiments.some(({ comparison_key }) => comparison_key !== first.comparison_key)) {
    return (
      <Panel title={TITLE}>
        <Warning>
          These experiments cannot be compared: they were tested on different data or with different
          metrics. A better number here does not mean a better model.
        </Warning>
        <DataTable title={TITLE} data={table} />
      </Panel>
    );
  }
  const rows = experiments.flatMap((experiment) => {
    const gain = gainOf(resultOf(experiment));
    return gain ? [{ experiment, gain }] : [];
  });
  const baselines = new Set(rows.map(({ experiment }) => resultOf(experiment)?.metrics.baseline));
  if (rows.length === 0 || baselines.size > 1) {
    return (
      <Panel title={TITLE}>
        <p className="mb-4 max-w-prose">
          {rows.length === 0
            ? "None of these experiments has a score."
            : "These experiments were tested on the same outcomes, but against different baselines. Compare their scores, not their gains."}
        </p>
        <DataTable title={TITLE} data={table} />
      </Panel>
    );
  }
  const scale = {
    low: Math.min(0, ...rows.map(({ gain }) => gain.lower)),
    high: Math.max(0, ...rows.map(({ gain }) => gain.upper)),
  };
  const missing = experiments.length - rows.length;
  return (
    <ChartPanel
      title={TITLE}
      table={table}
      basis={`${metricName(first.metric)} gained over the baseline, on the same outcomes. The mark is the gain, the bar its interval, which is wider for later attempts. An experiment is accepted only if the whole bar lies above the gain that it declared as its minimum.${missing ? ` Without a score and not drawn: ${missing}.` : ""}`}
    >
      <ul className="grid gap-4">
        {rows.map(({ experiment, gain }) => (
          <li key={experiment.id} className="grid gap-x-8 gap-y-2 lg:grid-cols-[18rem_1fr]">
            <div>
              <p className="font-medium">{experiment.title}</p>
              <p className="text-sm text-muted">{verdictOf(resultOf(experiment)).label}</p>
            </div>
            <div className="self-center">
              <p className="tabular-nums">{describeGain(gain)}</p>
              <GainBar
                gain={gain}
                scale={scale}
                accepted={resultOf(experiment)?.verdict === "accepted"}
              />
            </div>
          </li>
        ))}
      </ul>
    </ChartPanel>
  );
}

function tableOf(experiments: Experiment[]): TableData {
  return {
    headings: [
      "Experiment",
      "Attempt",
      "Declared",
      "Data",
      "Metric",
      "Result",
      "Score",
      "Baseline",
      "Gain and its interval",
    ],
    rows: experiments.map((experiment) => {
      const result = resultOf(experiment);
      const gain = gainOf(result);
      return [
        experiment.title,
        experiment.attempt,
        formatTime(experiment.at),
        experiment.challenge,
        metricName(experiment.metric),
        verdictOf(result).label,
        result?.metrics.candidate === undefined ? "None" : formatScore(result.metrics.candidate),
        result?.metrics.baseline === undefined ? "None" : formatScore(result.metrics.baseline),
        gain ? describeGain(gain) : "None",
      ];
    }),
  };
}

function Warning({ children }: { children: string | string[] }) {
  return (
    <p role="alert" className="mb-4 flex max-w-prose items-start gap-2">
      <TriangleAlert aria-hidden="true" className="mt-1 size-4.5 shrink-0 text-warning" />
      <span>{children}</span>
    </p>
  );
}

interface BarProps {
  gain: Gain;
  scale: { low: number; high: number };
  accepted: boolean;
}

function GainBar({ gain, scale, accepted }: BarProps) {
  const span = scale.high - scale.low || 1;
  const at = (value: number) => ((value - scale.low) / span) * 100;
  return (
    <div aria-hidden="true" className="mt-1">
      <div className="relative h-6 overflow-hidden rounded bg-raised/60">
        <span
          className={`absolute top-2 h-2 min-w-1 rounded ${accepted ? "bg-volume" : "bg-muted/60"}`}
          style={{ left: `${at(gain.lower)}%`, width: `${at(gain.upper) - at(gain.lower)}%` }}
        />
        <span
          className={`absolute top-1 size-4 -translate-x-1/2 rounded-full border-2 border-panel ${accepted ? "bg-link" : "bg-ink"}`}
          style={{ left: `${at(gain.value)}%` }}
        />
        <span
          className="absolute inset-y-0 w-0.5 bg-ink"
          style={{ left: `clamp(0px, ${at(0)}%, calc(100% - 2px))` }}
        />
      </div>
      <div className="relative h-5 text-sm text-muted">
        <span
          className="absolute -translate-x-1/2 whitespace-nowrap"
          style={{ left: `clamp(3rem, ${at(0)}%, calc(100% - 3rem))` }}
        >
          Like the baseline
        </span>
      </div>
    </div>
  );
}
