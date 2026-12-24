import { type PointerEvent, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import type { ExploitedCve } from "../../api/client";
import { COLOURS } from "../../colours";
import { formatProbability } from "../../format";
import { Tooltip } from "./Tooltip";
import { useWidth } from "./useSize";

const MARGIN = { top: 10, right: 12, bottom: 42, left: 48 };
// EPSS spans four orders of magnitude, so equal steps are factors of ten.
const LOWEST = 0.0001;
const TICKS = [0.0001, 0.001, 0.01, 0.1, 1];
const REACH = 16;

/** Severity against likelihood. The two stay on their own axes and are never combined. */
export function SignalScatter({ items, height }: { items: ExploitedCve[]; height: number }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const canvas = useRef<HTMLCanvasElement>(null);
  const [hovered, setHovered] = useState<ExploitedCve>();
  const navigate = useNavigate();
  const x = (score: number) => MARGIN.left + (score / 10) * (width - MARGIN.left - MARGIN.right);
  const y = (share: number) =>
    MARGIN.top +
    (Math.log10(Math.max(share, LOWEST)) / Math.log10(LOWEST)) *
      (height - MARGIN.top - MARGIN.bottom);
  const place = (item: ExploitedCve) => [x(item.cvss_score ?? 0), y(item.epss_score ?? 0)] as const;

  // biome-ignore lint/correctness/useExhaustiveDependencies: the scales follow from width and height
  useEffect(() => {
    const context = canvas.current?.getContext("2d");
    if (!canvas.current || !context) {
      return;
    }
    const ratio = window.devicePixelRatio || 1;
    canvas.current.width = width * ratio;
    canvas.current.height = height * ratio;
    context.scale(ratio, ratio);
    context.clearRect(0, 0, width, height);
    context.fillStyle = COLOURS.exploited;
    context.strokeStyle = COLOURS.canvas;
    for (const item of items) {
      const [cx, cy] = place(item);
      context.globalAlpha = 0.55;
      context.beginPath();
      context.arc(cx, cy, 4, 0, 2 * Math.PI);
      context.fill();
      context.stroke();
    }
  }, [items, width, height]);

  function find(event: PointerEvent) {
    const box = event.currentTarget.getBoundingClientRect();
    let nearest: ExploitedCve | undefined;
    let reach = REACH;
    for (const item of items) {
      const [cx, cy] = place(item);
      const distance = Math.hypot(cx - event.clientX + box.left, cy - event.clientY + box.top);
      if (distance < reach) {
        [nearest, reach] = [item, distance];
      }
    }
    setHovered(nearest);
  }

  const at = hovered && place(hovered);
  return (
    <div
      ref={ref}
      className={`relative ${hovered ? "cursor-pointer" : ""}`}
      style={{ height }}
      onPointerMove={find}
      onPointerLeave={() => setHovered(undefined)}
      onPointerUp={(event) => {
        if (hovered && event.pointerType === "mouse") {
          navigate(`/vulnerabilities/${hovered.cve_id}`);
        }
      }}
    >
      <svg
        role="img"
        aria-label="Exploited CVEs by CVSS score and EPSS score"
        width={width}
        height={height}
        className="absolute inset-0"
      >
        {TICKS.map((tick) => (
          <g key={tick}>
            <line
              x1={MARGIN.left}
              x2={width - MARGIN.right}
              y1={y(tick)}
              y2={y(tick)}
              className="stroke-line"
            />
            <text
              x={MARGIN.left - 8}
              y={y(tick) + 4}
              textAnchor="end"
              className="fill-muted text-xs tabular-nums"
            >
              {tick * 100}%
            </text>
          </g>
        ))}
        {[0, 2, 4, 6, 8, 10].map((score) => (
          <text
            key={score}
            x={x(score)}
            y={height - 24}
            textAnchor="middle"
            className="fill-muted text-xs"
          >
            {score}
          </text>
        ))}
        <text x={x(5)} y={height - 4} textAnchor="middle" className="fill-muted text-xs">
          Severity, CVSS score
        </text>
      </svg>
      <canvas ref={canvas} className="absolute inset-0 size-full" />
      {hovered && at && (
        <>
          <span
            className="pointer-events-none absolute size-3.5 -translate-1/2 rounded-full border-2 border-ink bg-exploited"
            style={{ left: at[0], top: at[1] }}
          />
          <Tooltip x={at[0]} y={at[1]} within={width}>
            <strong className="block">{hovered.cve_id}</strong>
            <span className="block">{hovered.name}</span>
            <span className="block text-muted">
              CVSS {hovered.cvss_version} {hovered.cvss_score?.toFixed(1)} by{" "}
              {hovered.cvss_provider}
            </span>
            <span className="block text-muted">
              EPSS {formatProbability(hovered.epss_score ?? 0)} by FIRST
            </span>
          </Tooltip>
        </>
      )}
    </div>
  );
}
