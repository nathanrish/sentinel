import type { ExerciseRun } from "../api/client";
import { ChartPanel } from "../components/Panel";
import { formatCount, formatDecimal, formatShare } from "../format";

const DOTS = 100;

/** How often the team was in time over all runs, and at which stage it noticed. */
export function RunShares({ run }: { run: ExerciseRun }) {
  const { exercise, outcome, runs } = run;
  const { stopped, noticed, median_days } = outcome;
  const stages = exercise.stages.map(({ id, name }) => ({ name, share: noticed[id] ?? 0 }));
  const seen = stages.reduce((sum, { share }) => sum + share, 0);
  const rows = [
    ...stages,
    { name: "Not noticed before it is too late", share: Math.max(1 - seen, 0) },
  ];
  const filled = Math.round(stopped * DOTS);
  return (
    <ChartPanel
      title="How often the team is in time"
      basis={`Shares of ${formatCount(runs)} simulated runs of this exercise, each up to about 3 points off. They follow from the assumptions below and measure nobody's defences.`}
      table={{
        headings: ["Outcome", "Share of the runs"],
        rows: [
          ["Stopped in time", formatShare(stopped)],
          ...rows.map(({ name, share }) => [
            name === "Not noticed before it is too late" ? name : `Noticed at: ${name}`,
            formatShare(share),
          ]),
        ],
      }}
    >
      <p>
        <strong className="figure text-4xl">{formatShare(stopped)}</strong>{" "}
        <span className="text-muted">
          of the runs are stopped in time
          {median_days !== null && `, half of them within ${formatDecimal(median_days, 0)} days`}
        </span>
      </p>
      <div
        role="img"
        aria-label={`${filled} of ${DOTS} dots stand for runs that are stopped in time`}
        className="mt-4 grid grid-cols-20 gap-1.5"
      >
        {Array.from({ length: DOTS }, (_, index) => (
          <span
            // biome-ignore lint/suspicious/noArrayIndexKey: the place is the identity
            key={index}
            className={`aspect-square rounded-full ${index < filled ? "bg-scenario" : "bg-severity-none/60"}`}
          />
        ))}
      </div>
      <p className="mt-2 text-sm text-muted">
        One dot is {formatCount(runs / DOTS)} runs. Green ones are stopped in time.
      </p>
      <h3 className="mt-6 font-semibold">When the team notices</h3>
      <ul className="mt-2 grid gap-3">
        {rows.map(({ name, share }) => (
          <li key={name}>
            <div className="flex justify-between gap-4">
              <span>{name}</span>
              <span className="tabular-nums">{formatShare(share)}</span>
            </div>
            <div className="mt-1 h-2 rounded-sm bg-raised/60">
              <div
                className={`h-full rounded-r-sm ${name === "Not noticed before it is too late" ? "bg-severity-none" : "bg-scenario"}`}
                style={{ width: `${share * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </ChartPanel>
  );
}
