import type { Calibration } from "../../api/client";
import { formatDecimal, formatQuantity } from "../../format";
import { useWidth } from "./useSize";

const HEIGHT = 230;
const MARGIN = { top: 40, bottom: 44 };

export const binLabel = ({ lower, upper }: Calibration["bins"][number]) =>
  `${Math.round(lower * 100)}–${Math.round(upper * 100)}%`;

/** How many results fell into each part of their forecast, against an even spread. */
export function ReliabilityChart({ bins }: { bins: Calibration["bins"] }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const even = bins.reduce((sum, { weeks }) => sum + weeks, 0) / bins.length;
  const highest = Math.max(even, ...bins.map(({ weeks }) => weeks));
  const slot = width / bins.length;
  const bar = Math.min(slot * 0.6, 88);
  const base = HEIGHT - MARGIN.bottom;
  const y = (weeks: number) => base - (weeks / highest) * (base - MARGIN.top);
  return (
    <div ref={ref}>
      <p className="mb-2 flex items-center gap-2 text-sm text-muted">
        <svg aria-hidden="true" width={28} height={4}>
          <path d="M0 2H28" className="stroke-ink" strokeWidth={1.5} strokeDasharray="5 4" />
        </svg>
        An even spread, {formatDecimal(even)} weeks in each part
      </p>
      <svg
        role="img"
        aria-label={`Results in each part of the forecast: ${bins
          .map((bin) => `${binLabel(bin)}, ${formatQuantity(bin.weeks, "week")}`)
          .join("; ")}`}
        width={width}
        height={HEIGHT}
        className="block"
      >
        {bins.map((bin, index) => {
          const middle = (index + 0.5) * slot;
          return (
            <g key={bin.lower} data-testid="bin">
              <rect
                x={middle - bar / 2}
                y={y(bin.weeks)}
                width={bar}
                height={base - y(bin.weeks)}
                rx={3}
                className="fill-forecast"
              />
              <text x={middle} y={base + 17} textAnchor="middle" className="fill-muted text-xs">
                {binLabel(bin)}
              </text>
              <text
                x={middle}
                y={Math.min(y(bin.weeks), y(even)) - 8}
                textAnchor="middle"
                className="fill-ink text-sm"
              >
                {formatQuantity(bin.weeks, "week")}
              </text>
            </g>
          );
        })}
        <line x1={0} x2={width} y1={base} y2={base} className="stroke-line" />
        <line
          x1={0}
          x2={width}
          y1={y(even)}
          y2={y(even)}
          className="stroke-ink"
          strokeWidth={1.5}
          strokeDasharray="5 4"
        />
        <text x={width / 2} y={HEIGHT - 6} textAnchor="middle" className="fill-muted text-xs">
          From the lowest to the highest counts
        </text>
      </svg>
    </div>
  );
}
