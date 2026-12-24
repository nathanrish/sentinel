import { type PointerEvent, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { volumeColour } from "../../colours";
import { formatMonth } from "../../format";
import { bandLabel, type LandscapeModel } from "../../overview/data";
import { type LandscapeHit, LandscapeTooltip } from "./LandscapeTooltip";
import { Tooltip } from "./Tooltip";
import { useWidth } from "./useSize";

const MARGIN = { top: 8, right: 8, bottom: 26, left: 34 };
const BANDS = 20;

/** The same data as the 3D surface, seen from above. */
export function LandscapeMap({ model, height }: { model: LandscapeModel; height: number }) {
  const [ref, width] = useWidth<HTMLDivElement>(960);
  const [hover, setHover] = useState<{ x: number; y: number; hit: LandscapeHit }>();
  const navigate = useNavigate();
  const cellWidth = (width - MARGIN.left - MARGIN.right) / model.weeks.length;
  const cellHeight = (height - MARGIN.top - MARGIN.bottom) / BANDS;
  const left = (week: number) => MARGIN.left + week * cellWidth;
  const top = (band: number) => MARGIN.top + (BANDS - 1 - band) * cellHeight;

  const beacons = useMemo(
    () =>
      model.beacons.map(({ item, week, band }) => {
        // Spread by date and score within the cell, so that neighbours stay apart.
        const day = (new Date(item.published_on ?? "").getUTCDay() + 6) % 7;
        const within = Math.min((item.cvss_score ?? 0) * 2 - band, 0.9);
        return { item, x: week + (day + 0.5) / 7, y: band + 0.05 + within * 0.9 };
      }),
    [model],
  );

  function find(event: PointerEvent<SVGSVGElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const [x, y] = [event.clientX - box.left, event.clientY - box.top];
    const nearest = beacons
      .map((beacon) => ({
        item: beacon.item,
        distance: Math.hypot(left(beacon.x) - x, top(beacon.y - 1) - y),
      }))
      .reduce((a, b) => (b.distance < a.distance ? b : a), {
        item: undefined as LandscapeModel["beacons"][number]["item"] | undefined,
        distance: 9,
      });
    if (nearest.item) {
      return { x, y, hit: { kind: "exploited" as const, item: nearest.item } };
    }
    const band = BANDS - 1 - Math.floor((y - MARGIN.top) / cellHeight);
    const week = model.weeks[Math.floor((x - MARGIN.left) / cellWidth)];
    const count = week?.scored[band];
    return week && count !== undefined
      ? { x, y, hit: { kind: "cell" as const, week, band: bandLabel(band), count } }
      : undefined;
  }

  const ticks = model.weeks.flatMap(({ week_start }, week) => {
    const month = new Date(week_start).getUTCMonth();
    const before = model.weeks[week - 1];
    const starts = before && new Date(before.week_start).getUTCMonth() !== month;
    return starts && month % (width < 600 ? 4 : 2) === 0 ? [{ week, week_start }] : [];
  });

  return (
    <div ref={ref} className="relative">
      {/* biome-ignore lint/a11y/useKeyWithClickEvents: the table and the CVE list open the same CVEs */}
      <svg
        role="img"
        aria-label="Map of CVEs published by week and CVSS score, with a dot on each exploited CVE"
        width={width}
        height={height}
        className="block"
        onPointerMove={(event) => setHover(find(event))}
        onPointerLeave={() => setHover(undefined)}
        onClick={() => {
          if (hover?.hit.kind === "exploited") {
            navigate(`/vulnerabilities/${hover.hit.item.cve_id}`);
          }
        }}
        style={{ cursor: hover?.hit.kind === "exploited" ? "pointer" : undefined }}
      >
        {model.weeks.map((week, column) => (
          <g key={week.week_start}>
            {week.scored.map((count, band) => (
              <rect
                // biome-ignore lint/suspicious/noArrayIndexKey: the band is the identity
                key={band}
                x={left(column)}
                y={top(band)}
                width={Math.max(cellWidth - 1, 1)}
                height={cellHeight - 1}
                rx={1.5}
                fill={volumeColour((count / model.highest) ** 0.6)}
              />
            ))}
          </g>
        ))}
        {beacons.map(({ item, x, y }) => (
          <circle
            key={item.cve_id}
            cx={left(x)}
            cy={top(y - 1)}
            r={3.5}
            strokeWidth={1.5}
            className="fill-exploited stroke-canvas"
          />
        ))}
        {[0, 2, 4, 6, 8, 10].map((score) => (
          <text
            key={score}
            x={MARGIN.left - 8}
            y={top(score * 2 - 1) + 4}
            textAnchor="end"
            className="fill-muted text-xs"
          >
            {score}
          </text>
        ))}
        {ticks.map(({ week, week_start }) => (
          <text key={week} x={left(week)} y={height - 6} className="fill-muted text-xs">
            {formatMonth(week_start)}
          </text>
        ))}
      </svg>
      {hover && (
        <Tooltip x={hover.x} y={hover.y} within={width}>
          <LandscapeTooltip hit={hover.hit} />
        </Tooltip>
      )}
    </div>
  );
}
