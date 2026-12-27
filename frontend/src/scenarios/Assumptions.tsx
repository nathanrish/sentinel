import { Check, TriangleAlert } from "lucide-react";
import type { StatedAssumption } from "../api/client";
import { Panel } from "../components/Panel";

/** The result if one assumption is at one end of its range. */
export interface RangeEnd {
  assumption: string;
  end: "low" | "likely" | "high";
  value: number;
  label: string;
  /** What it means, and whether that needs attention. */
  note?: { text: string; warns: boolean };
}

interface Props {
  assumptions: StatedAssumption[];
  /** What the calculation takes for granted, whatever the numbers are. */
  ofTheModel: string[];
  /** The result with every assumption at its likely value. Missing if there is none. */
  likely: number | undefined;
  likelyLabel: string;
  ends: RangeEnd[];
  /** The end of the scale. The highest value, if it is missing. */
  highest?: number;
}

/** Every assumption, and what a wrong one does to the result. */
export function Assumptions(props: Props) {
  const { assumptions, ofTheModel, likely, likelyLabel, ends } = props;
  const highest = props.highest ?? (Math.max(likely ?? 0, ...ends.map(({ value }) => value)) || 1);
  const rows = assumptions
    .map((assumption) => {
      const own = ends.filter((item) => item.assumption === assumption.id);
      const values = own.map(({ value }) => value);
      const swing = own.length > 0 ? Math.max(...values) - Math.min(...values) : 0;
      return { ...assumption, own, swing };
    })
    .sort((a, b) => b.swing - a.swing);
  return (
    <Panel title="Assumptions, and what changes if they are wrong">
      {likely !== undefined && (
        <>
          <p className="max-w-prose text-muted">
            One assumption at a time goes to the low and to the high end of its range, while the
            others stay at their likely value. The ones that move the result most come first.
          </p>
          <Legend likely={likelyLabel} />
        </>
      )}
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
            {likely !== undefined && own.length > 0 && (
              <div>
                <Swing ends={own} likely={likely} highest={highest} />
                <dl className="mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-2">
                  {own.map((item) => (
                    <End key={item.end} {...item} />
                  ))}
                </dl>
              </div>
            )}
          </li>
        ))}
      </ol>
      <h3 className="mt-4 font-semibold">What the calculation itself assumes</h3>
      <ul className="mt-2 grid max-w-prose list-disc gap-1 pl-5 text-muted">
        {ofTheModel.map((statement) => (
          <li key={statement}>{statement}</li>
        ))}
      </ul>
    </Panel>
  );
}

function Legend({ likely }: { likely: string }) {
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
        {likely}
      </li>
    </ul>
  );
}

interface SwingProps {
  ends: RangeEnd[];
  likely: number;
  highest: number;
}

/** How far the result moves, on the same scale for every assumption. */
function Swing({ ends, likely, highest }: SwingProps) {
  const at = (value: number) => `${(value / highest) * 100}%`;
  const values = ends.map(({ value }) => value);
  const least = Math.min(...values);
  return (
    <div aria-hidden="true" className="relative mx-2 h-6">
      <span className="absolute inset-x-0 top-1/2 h-px bg-line" />
      <span
        className="absolute top-1/2 h-1.5 -translate-y-1/2 bg-scenario/50"
        style={{ left: at(least), width: at(Math.max(...values) - least) }}
      />
      <span
        className="absolute inset-y-0 border-l-2 border-dashed border-ink"
        style={{ left: at(likely) }}
      />
      {ends.map(({ end, value }) => (
        <span
          key={end}
          className={`absolute top-1/2 size-3.5 -translate-1/2 rounded-full border-2 border-scenario ${end === "high" ? "bg-scenario" : "bg-panel"}`}
          style={{ left: at(value) }}
        />
      ))}
    </div>
  );
}

function End({ end, label, note }: RangeEnd) {
  const Icon = note?.warns ? TriangleAlert : Check;
  return (
    <div>
      <dt className="text-sm text-muted">{end === "low" ? "At the low end" : "At the high end"}</dt>
      <dd>
        <span className="tabular-nums">{label}</span>
        {note && (
          <span className="mt-0.5 flex items-start gap-1.5 text-sm">
            <Icon
              aria-hidden="true"
              className={`mt-0.5 size-4 shrink-0 ${note.warns ? "text-warning" : "text-muted"}`}
            />
            {note.text}
          </span>
        )}
      </dd>
    </div>
  );
}
