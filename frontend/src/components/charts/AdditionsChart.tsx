import { useState } from "react";
import type { Forecast } from "../../api/client";
import { formatDate, formatDecimal, formatMonth, formatShortDate } from "../../format";
import type { Bin } from "../../overview/data";
import { Tooltip } from "./Tooltip";
import { useWidth } from "./useSize";

const MARGIN = { top: 20, right: 6, bottom: 26, left: 34 };

interface Props {
  bins: Bin[];
  monthly: boolean;
  /** Weekly forecasts, drawn apart from what was observed. */
  forecasts?: Forecast[];
  height?: number;
  /** Whether the counts are split by known ransomware use. */
  split?: boolean;
}

export function niceCeiling(value: number): number {
  const scale = 10 ** Math.floor(Math.log10(Math.max(value, 1)));
  return ([1, 2, 4, 5, 10].find((step) => step * scale >= value) ?? 10) * scale;
}

/** Additions to KEV by week or month, and the range of each forecast. */
export function AdditionsChart({
  bins,
  monthly,
  forecasts = [],
  height = 230,
  split = true,
}: Props) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hovered, setHovered] = useState<number>();
  const byWeek = new Map(forecasts.map((forecast) => [forecast.week_start, forecast]));
  const known = new Set(bins.map(({ start }) => start));
  const slots = [
    ...bins.map((bin) => ({ start: bin.start, bin, forecast: byWeek.get(bin.start) })),
    ...forecasts
      .filter(({ week_start }) => !known.has(week_start) && week_start > (bins.at(-1)?.start ?? ""))
      .map((forecast) => ({ start: forecast.week_start, bin: undefined, forecast })),
  ];
  const highest = Math.max(
    ...slots.map(({ bin, forecast }) =>
      Math.max(bin ? bin.known + bin.unknown : 0, forecast?.upper ?? 0),
    ),
  );
  const ceiling = niceCeiling(highest);
  const slot = (width - MARGIN.left - MARGIN.right) / slots.length;
  const bar = Math.min(Math.max(slot - 2, 1), 24);
  const middle = (index: number) => MARGIN.left + (index + 0.5) * slot;
  const y = (count: number) =>
    MARGIN.top + (1 - count / ceiling) * (height - MARGIN.top - MARGIN.bottom);
  const every = Math.ceil(slots.length / Math.max(Math.floor(width / 90), 2));
  const current = hovered === undefined ? undefined : slots[hovered];

  return (
    <div ref={ref} className="relative">
      <svg
        role="img"
        aria-label={`CVEs added to KEV by ${monthly ? "month" : "week"}`}
        width={width}
        height={height}
        className="block touch-pan-y"
        onPointerMove={(event) => {
          const x = event.clientX - event.currentTarget.getBoundingClientRect().left;
          const index = Math.floor((x - MARGIN.left) / slot);
          setHovered(slots[index] ? index : undefined);
        }}
        onPointerLeave={() => setHovered(undefined)}
      >
        {[0, 0.5, 1].map((share) => (
          <g key={share}>
            <line
              x1={MARGIN.left}
              x2={width - MARGIN.right}
              y1={y(share * ceiling)}
              y2={y(share * ceiling)}
              className="stroke-line"
            />
            <text
              x={MARGIN.left - 8}
              y={y(share * ceiling) + 4}
              textAnchor="end"
              className="fill-muted text-xs tabular-nums"
            >
              {share * ceiling}
            </text>
          </g>
        ))}
        {current && hovered !== undefined && (
          <rect
            x={MARGIN.left + hovered * slot}
            y={MARGIN.top}
            width={slot}
            height={height - MARGIN.top - MARGIN.bottom}
            className="fill-raised"
          />
        )}
        {slots.map(({ start, bin, forecast }, index) => (
          <g key={start}>
            {bin && bin.known + bin.unknown > 0 && (
              <>
                <rect
                  x={middle(index) - bar / 2}
                  y={y(bin.known + bin.unknown)}
                  width={bar}
                  height={y(bin.known) - y(bin.known + bin.unknown)}
                  rx={Math.min(bar / 4, 3)}
                  className="fill-exploited/50"
                />
                <rect
                  x={middle(index) - bar / 2}
                  y={y(bin.known)}
                  width={bar}
                  height={y(0) - y(bin.known)}
                  className="fill-exploited"
                />
              </>
            )}
            {forecast && <Range forecast={forecast} x={middle(index)} width={bar} y={y} />}
            {index % every === 0 && slots.length - index > every / 3 && (
              <text
                x={Math.max(middle(index), MARGIN.left + 14)}
                y={height - 6}
                textAnchor="middle"
                className="fill-muted text-xs"
              >
                {monthly ? formatMonth(start) : formatShortDate(start)}
              </text>
            )}
          </g>
        ))}
      </svg>
      {current && hovered !== undefined && (
        <Tooltip x={middle(hovered)} y={height / 2} within={width}>
          <span className="block text-muted">
            {monthly ? formatMonth(current.start) : `Week of ${formatDate(current.start)}`}
          </span>
          {current.bin && (
            <>
              <strong className="block">{current.bin.known + current.bin.unknown} added</strong>
              {split && (
                <span className="block text-muted">
                  {current.bin.known} with known ransomware use
                </span>
              )}
            </>
          )}
          {current.forecast && (
            <span className="block">
              Forecast {current.forecast.lower} to {current.forecast.upper}, expected{" "}
              {formatDecimal(current.forecast.expected)}
            </span>
          )}
        </Tooltip>
      )}
    </div>
  );
}

interface RangeProps {
  forecast: Forecast;
  x: number;
  width: number;
  y: (count: number) => number;
}

function Range({ forecast, x, width, y }: RangeProps) {
  const half = Math.max(width / 2, 3) + 1;
  return (
    <g data-testid="forecast-range">
      <rect
        x={x - half}
        y={y(forecast.upper)}
        width={half * 2}
        height={y(forecast.lower) - y(forecast.upper)}
        rx={3}
        strokeWidth={1.5}
        className="fill-forecast/20 stroke-forecast"
      />
      <line
        x1={x - half}
        x2={x + half}
        y1={y(forecast.expected)}
        y2={y(forecast.expected)}
        strokeWidth={2}
        className="stroke-forecast"
      />
    </g>
  );
}

interface LegendProps {
  withForecast: boolean;
  split?: boolean;
}

export function AdditionsLegend({ withForecast, split = true }: LegendProps) {
  return (
    <ul className="mb-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
      <Key className="bg-exploited">{split ? "Known ransomware use" : "Added to KEV"}</Key>
      {split && <Key className="bg-exploited/50">No known ransomware use</Key>}
      {withForecast && (
        <Key className="border border-forecast bg-forecast/20">
          Forecast range and expected value
        </Key>
      )}
    </ul>
  );
}

function Key({ className, children }: { className: string; children: string }) {
  return (
    <li className="flex items-center gap-2">
      <span className={`size-3 rounded-sm ${className}`} />
      {children}
    </li>
  );
}
