import { Check, TriangleAlert } from "lucide-react";
import type { AssumptionShift, Scenario, ScenarioResult } from "../api/client";
import { Panel } from "../components/Panel";
import { describeShift, formatAmount, holds } from "./model";

/** Every assumption, and what a wrong one does to the plan. */
export function Assumptions({ scenario, result }: { scenario: Scenario; result: ScenarioResult }) {
  const { best, shifts, model_assumptions } = result;
  const highest = Math.max(best?.loss ?? 0, ...shifts.map(({ kept }) => kept.loss)) || 1;
  const rows = result.assumptions
    .map((assumption) => {
      const own = shifts.filter((shift) => shift.assumption === assumption.id);
      const losses = own.map(({ kept }) => kept.loss);
      const swing = own.length > 0 ? Math.max(...losses) - Math.min(...losses) : 0;
      return { ...assumption, own, swing };
    })
    .sort((a, b) => b.swing - a.swing);
  return (
    <Panel title="Assumptions, and what changes if they are wrong">
      {best && (
        <p className="max-w-prose text-muted">
          One assumption at a time goes to the low and to the high end of its range, while the
          others stay at their likely value. The ones that move the plan's loss most come first.
        </p>
      )}
      {best && <Legend loss={best.loss} unit={scenario.loss_unit} />}
      <ol className="mt-2">
        {rows.map(({ id, statement, basis, own }) => (
          <li
            key={id}
            data-testid="assumption"
            className="grid gap-x-10 gap-y-4 border-t border-line py-5 first:border-t-0 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]"
          >
            <div>
              <p className="max-w-prose">{statement}</p>
              <p className="mt-1 text-sm text-muted">Basis: {basis}</p>
            </div>
            {best && own.length > 0 && (
              <div>
                <Swing shifts={own} base={best.loss} highest={highest} />
                <dl className="mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-2">
                  {own.map((shift) => (
                    <End key={shift.end} scenario={scenario} shift={shift} />
                  ))}
                </dl>
              </div>
            )}
          </li>
        ))}
      </ol>
      <h3 className="mt-4 font-semibold">What the calculation itself assumes</h3>
      <ul className="mt-2 grid max-w-prose list-disc gap-1 pl-5 text-muted">
        {model_assumptions.map((statement) => (
          <li key={statement}>{statement}</li>
        ))}
      </ul>
    </Panel>
  );
}

function Legend({ loss, unit }: { loss: number; unit: string }) {
  return (
    <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
      <li className="flex items-center gap-2">
        <span aria-hidden="true" className="size-3 rounded-full border-2 border-scenario" /> Low end
      </li>
      <li className="flex items-center gap-2">
        <span aria-hidden="true" className="size-3 rounded-full bg-scenario" /> High end
      </li>
      <li className="flex items-center gap-2">
        <span aria-hidden="true" className="h-4 border-l-2 border-dashed border-ink" /> Likely:{" "}
        {formatAmount(loss)} {unit} left
      </li>
    </ul>
  );
}

interface SwingProps {
  shifts: AssumptionShift[];
  base: number;
  highest: number;
}

/** How far the loss of the plan moves, on the same scale for every assumption. */
function Swing({ shifts, base, highest }: SwingProps) {
  const at = (loss: number) => `${(loss / highest) * 100}%`;
  const losses = shifts.map(({ kept }) => kept.loss);
  const least = Math.min(...losses);
  return (
    <div aria-hidden="true" className="relative mx-2 h-6">
      <span className="absolute inset-x-0 top-1/2 h-px bg-line" />
      <span
        className="absolute top-1/2 h-1.5 -translate-y-1/2 bg-scenario/50"
        style={{ left: at(least), width: at(Math.max(...losses) - least) }}
      />
      <span
        className="absolute inset-y-0 border-l-2 border-dashed border-ink"
        style={{ left: at(base) }}
      />
      {shifts.map(({ end, kept }) => (
        <span
          key={end}
          className={`absolute top-1/2 size-3.5 -translate-1/2 rounded-full border-2 border-scenario ${end === "high" ? "bg-scenario" : "bg-panel"}`}
          style={{ left: at(kept.loss) }}
        />
      ))}
    </div>
  );
}

function End({ scenario, shift }: { scenario: Scenario; shift: AssumptionShift }) {
  const Icon = holds(shift) ? Check : TriangleAlert;
  return (
    <div>
      <dt className="text-sm text-muted">
        {shift.end === "low" ? "At the low end" : "At the high end"}
      </dt>
      <dd>
        <span className="tabular-nums">{formatAmount(shift.kept.loss)} left</span>
        <span className="mt-0.5 flex items-start gap-1.5 text-sm">
          <Icon
            aria-hidden="true"
            className={`mt-0.5 size-4 shrink-0 ${holds(shift) ? "text-muted" : "text-warning"}`}
          />
          {describeShift(scenario, shift)}
        </span>
      </dd>
    </div>
  );
}
