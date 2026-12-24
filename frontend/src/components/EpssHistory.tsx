import { type PointerEvent, type ReactNode, useState } from "react";
import type { EpssHistoryPoint } from "../api/client";
import { formatDate, formatProbability } from "../format";

const DAY_MS = 86_400_000;
const CEILINGS = [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1];

const time = (point: EpssHistoryPoint) => Date.parse(point.day);
const describe = (score: number | null) =>
  score === null ? "Not scored" : formatProbability(score);

/** Each model's part of the history. Scores of two models are not comparable, so no line joins them. */
function splitByModel(points: EpssHistoryPoint[]): EpssHistoryPoint[][] {
  const parts: EpssHistoryPoint[][] = [];
  for (const point of points) {
    const part = parts.at(-1);
    if (part && part[0]?.model_version === point.model_version) {
      part.push(point);
    } else {
      parts.push([point]);
    }
  }
  return parts;
}

/** A score holds until the next point, so the line moves in steps. Days without a score leave a gap. */
function stepPath(
  points: EpssHistoryPoint[],
  end: number,
  left: (moment: number) => number,
  top: (score: number) => number,
): string {
  let drawing = false;
  return points
    .map((point, index) => {
      if (point.score === null) {
        drawing = false;
        return "";
      }
      const next = points[index + 1];
      const height = top(point.score);
      const start = drawing ? `V${height}` : `M${left(time(point))},${height}`;
      drawing = true;
      return `${start}H${left(next ? time(next) : end)}`;
    })
    .join("");
}

export function EpssHistory({ points }: { points: EpssHistoryPoint[] }) {
  const first = points[0];
  const last = points.at(-1);
  if (!first || !last) {
    return (
      <p className="mt-4 text-muted">
        SENTINEL keeps score history for recent and exploited CVEs only.
      </p>
    );
  }
  if (first.day === last.day) {
    return <p className="mt-4 text-muted">The score history starts on {formatDate(first.day)}.</p>;
  }
  const models = new Set(points.map((point) => point.model_version));
  return (
    <figure className="mt-6 max-w-3xl">
      <figcaption className="font-semibold">Score history</figcaption>
      <Chart points={points} first={first} last={last} />
      {models.size > 1 && (
        <p className="mt-3 text-sm text-muted">
          FIRST changed its model at each dashed line. A jump there does not mean that the risk
          changed.
        </p>
      )}
      <details className="mt-3">
        <summary className="cursor-pointer text-link">Show as a table</summary>
        <HistoryTable points={points} />
      </details>
    </figure>
  );
}

interface ChartProps {
  points: EpssHistoryPoint[];
  first: EpssHistoryPoint;
  last: EpssHistoryPoint;
}

function Chart({ points, first, last }: ChartProps) {
  const [hovered, setHovered] = useState<number | null>(null);
  const start = time(first);
  const span = time(last) - start;
  const highest = Math.max(...points.map(({ score }) => score ?? 0));
  const ceiling = CEILINGS.find((value) => value >= highest) ?? 1;
  const left = (moment: number) => ((moment - start) / span) * 100;
  const top = (score: number) => (1 - score / ceiling) * 100;
  const parts = splitByModel(points);
  const current = hovered === null ? null : points.findLast((point) => time(point) <= hovered);

  function follow(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const share = Math.min(Math.max((event.clientX - box.left) / box.width, 0), 1);
    setHovered(start + Math.round((share * span) / DAY_MS) * DAY_MS);
  }

  return (
    <div className="mt-4 grid grid-cols-[auto_1fr] gap-x-3 text-sm text-muted">
      <div className="flex h-44 flex-col justify-between text-right tabular-nums">
        <span className="-translate-y-1/2">{ceiling * 100}%</span>
        <span className="translate-y-1/2">0%</span>
      </div>
      <div
        className="relative h-44 touch-pan-y border-y border-line"
        onPointerMove={follow}
        onPointerDown={follow}
        onPointerLeave={() => setHovered(null)}
      >
        <svg
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          className="absolute inset-0 size-full overflow-visible"
          role="img"
          aria-label={`EPSS score from ${formatDate(first.day)} to ${formatDate(last.day)}`}
        >
          {parts.map((part, index) => {
            const next = parts[index + 1]?.[0];
            return (
              <path
                key={part[0]?.day}
                data-testid="epss-line"
                d={stepPath(part, time(next ?? last), left, top)}
                className="fill-none stroke-link"
                strokeWidth={2}
                strokeLinejoin="round"
                vectorEffect="non-scaling-stroke"
              />
            );
          })}
        </svg>
        {parts.slice(1).flatMap(([change]) =>
          change ? (
            <Marker
              key={change.day}
              position={left(time(change))}
              line="border-dashed border-muted"
              label="top-1 bg-canvas px-1"
            >
              New model
            </Marker>
          ) : (
            []
          ),
        )}
        {hovered !== null && current && (
          <Marker
            position={left(hovered)}
            line="border-ink"
            label="top-8 z-10 rounded-md border border-line bg-panel px-3 py-2"
          >
            <span className="block font-semibold text-ink">{describe(current.score)}</span>
            {formatDate(new Date(hovered).toISOString())}
          </Marker>
        )}
      </div>
      <div className="col-start-2 mt-2 flex justify-between">
        <span>{formatDate(first.day)}</span>
        <span>{formatDate(last.day)}</span>
      </div>
    </div>
  );
}

interface MarkerProps {
  position: number;
  line: string;
  label: string;
  children: ReactNode;
}

/** A vertical line with a label on the side that has room for it. */
function Marker({ position, line, label, children }: MarkerProps) {
  return (
    <div
      className={`pointer-events-none absolute inset-y-0 border-l ${line}`}
      style={{ left: `${position}%` }}
    >
      <div
        className={`absolute whitespace-nowrap ${position > 60 ? "right-1" : "left-1"} ${label}`}
      >
        {children}
      </div>
    </div>
  );
}

function HistoryTable({ points }: { points: EpssHistoryPoint[] }) {
  return (
    <div className="mt-3 max-h-80 overflow-auto rounded-lg border border-line">
      <table className="w-full text-left">
        <thead className="bg-panel text-sm text-muted">
          <tr>
            {["From", "Score", "Model"].map((heading) => (
              <th key={heading} scope="col" className="px-4 py-2 font-medium">
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {points.toReversed().map(({ day, score, model_version }) => (
            <tr key={day} className="border-t border-line">
              <th scope="row" className="px-4 py-2 font-normal">
                {formatDate(day)}
              </th>
              <td className="px-4 py-2 tabular-nums">{describe(score)}</td>
              <td className="px-4 py-2 text-muted">{model_version}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
