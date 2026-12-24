import { useState } from "react";
import type { Forecast } from "../../api/client";
import { formatDecimal, formatProbability } from "../../format";
import { DataTable, TableToggle } from "../Panel";
import { Tooltip } from "./Tooltip";
import { useWidth } from "./useSize";

const HEIGHT = 250;
const MARGIN = { top: 26, bottom: 40 };

/** The probability that the model gives to each count. */
export function Distribution({ forecast }: { forecast: Forecast }) {
  const [asTable, setAsTable] = useState(false);
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hovered, setHovered] = useState<number>();
  const { distribution, lower, upper, expected } = forecast;
  const highest = Math.max(...distribution);
  const slot = width / distribution.length;
  const bar = Math.min(Math.max(slot - 2, 1), 24);
  const middle = (count: number) => (count + 0.5) * slot;
  const base = HEIGHT - MARGIN.bottom;
  const y = (share: number) => base - (share / highest) * (base - MARGIN.top);
  const step = Math.ceil(distribution.length / Math.max(Math.floor(width / 44), 2) / 5) * 5;
  const share = hovered === undefined ? undefined : distribution[hovered];
  const title = "Probability of each count";

  return (
    <figure className="min-w-0">
      <figcaption className="mb-1 flex justify-between gap-4">
        <span>{title}</span>
        <TableToggle title={title} pressed={asTable} onChange={setAsTable} />
      </figcaption>
      {asTable ? (
        <DataTable
          title={title}
          data={{
            headings: ["Additions", "Probability", "In the range"],
            rows: distribution.map((value, count) => [
              count,
              formatProbability(value),
              count >= lower && count <= upper ? "Yes" : "No",
            ]),
          }}
        />
      ) : (
        <div ref={ref} className="relative">
          <svg
            role="img"
            aria-label={`Probability of each number of additions, highest near ${formatDecimal(expected, 0)}`}
            width={width}
            height={HEIGHT}
            className="block touch-pan-y"
            onPointerMove={(event) => {
              const x = event.clientX - event.currentTarget.getBoundingClientRect().left;
              setHovered(Math.min(Math.max(Math.floor(x / slot), 0), distribution.length - 1));
            }}
            onPointerLeave={() => setHovered(undefined)}
          >
            <rect
              x={lower * slot}
              y={MARGIN.top}
              width={(upper - lower + 1) * slot}
              height={base - MARGIN.top}
              rx={3}
              className="fill-forecast/10"
            />
            <text
              x={middle((lower + upper) / 2)}
              y={16}
              textAnchor="middle"
              className="fill-ink text-sm"
            >
              {lower} to {upper}
            </text>
            {distribution.map((value, count) => (
              <rect
                // biome-ignore lint/suspicious/noArrayIndexKey: the count is the identity
                key={count}
                data-testid="probability"
                x={middle(count) - bar / 2}
                y={y(value)}
                width={bar}
                height={base - y(value)}
                rx={Math.min(bar / 4, 3)}
                className={
                  count === hovered
                    ? "fill-ink"
                    : count >= lower && count <= upper
                      ? "fill-forecast"
                      : "fill-forecast/35"
                }
              />
            ))}
            <line x1={0} x2={width} y1={base} y2={base} className="stroke-line" />
            {distribution.map(
              (_, count) =>
                count % step === 0 && (
                  <text
                    // biome-ignore lint/suspicious/noArrayIndexKey: the count is the identity
                    key={count}
                    x={middle(count)}
                    y={base + 16}
                    textAnchor="middle"
                    className="fill-muted text-xs"
                  >
                    {count}
                  </text>
                ),
            )}
            <text x={width / 2} y={HEIGHT - 4} textAnchor="middle" className="fill-muted text-xs">
              CVEs added to KEV in the week
            </text>
          </svg>
          {hovered !== undefined && share !== undefined && (
            <Tooltip x={middle(hovered)} y={HEIGHT / 2} within={width}>
              <strong className="block">{formatProbability(share)}</strong>
              <span className="text-muted">chance of exactly {hovered}</span>
            </Tooltip>
          )}
        </div>
      )}
    </figure>
  );
}
