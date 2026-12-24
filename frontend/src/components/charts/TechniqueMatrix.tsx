import { useMemo, useState } from "react";
import { Link } from "react-router";
import type { AttackMatrix } from "../../api/client";
import { attackPath } from "../../attack";
import { VOLUME_GRADIENT, volumeColour } from "../../colours";
import { formatQuantity } from "../../format";
import type { TableData } from "../Panel";
import { Tooltip } from "./Tooltip";
import { useWidth } from "./useSize";

type Technique = AttackMatrix["techniques"][number];

// The order in which MITRE draws the matrix. A tactic that is new to it goes last.
const ORDER = [
  "Reconnaissance",
  "Resource Development",
  "Initial Access",
  "Execution",
  "Persistence",
  "Privilege Escalation",
  "Stealth",
  "Defense Impairment",
  "Defense Evasion",
  "Credential Access",
  "Discovery",
  "Lateral Movement",
  "Collection",
  "Command and Control",
  "Exfiltration",
  "Impact",
];
const rank = (name: string) => (ORDER.indexOf(name) + ORDER.length + 1) % (ORDER.length + 1);

export function matrixColumns({ tactics, techniques }: AttackMatrix) {
  return tactics
    .toSorted((a, b) => rank(a.name) - rank(b.name))
    .map((tactic) => ({
      tactic,
      techniques: techniques
        .filter((technique) => technique.tactics.includes(tactic.attack_id))
        .toSorted((a, b) => b.groups - a.groups || a.name.localeCompare(b.name)),
    }));
}

export const matrixTable = (matrix: AttackMatrix): TableData => ({
  headings: ["Technique", "Name", "Tactics", "Groups"],
  rows: matrix.techniques
    .toSorted((a, b) => b.groups - a.groups)
    .map(({ attack_id, name, tactics, groups }) => [
      attack_id,
      name,
      matrix.tactics
        .filter((tactic) => tactics.includes(tactic.attack_id))
        .map((tactic) => tactic.name)
        .join(", "),
      groups,
    ]),
});

const highestOf = ({ techniques }: AttackMatrix) =>
  Math.max(1, ...techniques.map(({ groups }) => groups));
const shade = (groups: number, highest: number) => volumeColour((groups / highest) ** 0.6 * 0.85);

export function MatrixLegend({ matrix }: { matrix: AttackMatrix }) {
  return (
    <span className="flex items-center gap-2 text-sm text-muted">
      0
      <span className="h-2 w-24 rounded-full" style={{ background: VOLUME_GRADIENT }} />
      {formatQuantity(highestOf(matrix), "group")}
    </span>
  );
}

const GAP = 2;

/** The whole matrix at a glance. Each tile is a technique under its tactic. */
export function MatrixOverview({ matrix }: { matrix: AttackMatrix }) {
  const [ref, width] = useWidth<HTMLDivElement>(1100);
  const [hovered, setHovered] = useState<{ technique: Technique; x: number; y: number }>();
  const columns = useMemo(() => matrixColumns(matrix), [matrix]);
  const highest = highestOf(matrix);
  const column = Math.max(width / columns.length, 74);
  const perRow = Math.max(Math.floor((column - 10) / 18), 3);
  const tile = (column - 10) / perRow - GAP;
  const rows = Math.max(...columns.map(({ techniques }) => Math.ceil(techniques.length / perRow)));
  const height = rows * (tile + GAP) + 44;

  return (
    <div ref={ref}>
      {/* biome-ignore lint/a11y/noNoninteractiveTabindex: it scrolls on narrow screens */}
      <section tabIndex={0} aria-label="Techniques by tactic" className="overflow-x-auto">
        <div className="relative" style={{ width: column * columns.length, height }}>
          <svg
            role="img"
            aria-label="Techniques by tactic, shaded by the number of groups that use them"
            width="100%"
            height={height}
            onPointerLeave={() => setHovered(undefined)}
          >
            {columns.map(({ tactic, techniques }, index) => (
              <g key={tactic.attack_id} transform={`translate(${index * column}, 0)`}>
                {tactic.name.split(/ (?=\S+$)/).map((word, line) => (
                  <text
                    key={word}
                    y={13 + line * 15}
                    className="fill-muted text-xs [font-stretch:75%]"
                  >
                    {word}
                  </text>
                ))}
                {techniques.map((technique, position) => {
                  const x = (position % perRow) * (tile + GAP);
                  const y = 38 + Math.floor(position / perRow) * (tile + GAP);
                  return (
                    <rect
                      key={technique.attack_id}
                      x={x}
                      y={y}
                      width={tile}
                      height={tile}
                      rx={2.5}
                      fill={shade(technique.groups, highest)}
                      strokeWidth={1.5}
                      className={
                        hovered?.technique === technique ? "stroke-ink" : "stroke-transparent"
                      }
                      onPointerEnter={() =>
                        setHovered({ technique, x: index * column + x + tile / 2, y: y + tile / 2 })
                      }
                    />
                  );
                })}
              </g>
            ))}
          </svg>
          {hovered && (
            <Tooltip x={hovered.x} y={hovered.y} within={column * columns.length}>
              <strong className="block">{hovered.technique.name}</strong>
              <span className="block text-muted">
                {hovered.technique.attack_id}, used by{" "}
                {formatQuantity(hovered.technique.groups, "group")}
              </span>
            </Tooltip>
          )}
        </div>
      </section>
    </div>
  );
}

/** The matrix with names, in which every technique is a link. */
export function MatrixGrid({ matrix, version }: { matrix: AttackMatrix; version?: string }) {
  const columns = useMemo(() => matrixColumns(matrix), [matrix]);
  const highest = highestOf(matrix);
  return (
    <section
      // biome-ignore lint/a11y/noNoninteractiveTabindex: a scrolling region has to be reachable by keyboard
      tabIndex={0}
      aria-label="Techniques by tactic"
      className="relative max-h-[75vh] overflow-auto rounded-xl"
    >
      <div className="flex w-max gap-1.5 pb-2">
        {columns.map(({ tactic, techniques }) => (
          <section key={tactic.attack_id} aria-label={tactic.name} className="w-40">
            <h3 className="sticky top-0 z-10 flex min-h-16 flex-col justify-end bg-panel pb-2 text-sm font-semibold">
              <Link
                to={attackPath("tactic", tactic.attack_id, version)}
                className="underline-offset-4 hover:underline"
              >
                {tactic.name}
              </Link>
              <span className="block font-normal text-muted">
                {formatQuantity(techniques.length, "technique")}
              </span>
            </h3>
            <ul className="grid gap-1">
              {techniques.map(({ attack_id, name, groups }) => {
                const share = (groups / highest) ** 0.6 * 0.85;
                return (
                  <li key={attack_id}>
                    <Link
                      to={attackPath("technique", attack_id, version)}
                      className="flex min-h-11 items-start justify-between gap-2 rounded px-2 py-1.5 text-sm leading-tight hover:brightness-125 focus-visible:-outline-offset-2"
                      style={{
                        background: volumeColour(share),
                        color: share > 0.56 ? "#060818" : "#ffffff",
                      }}
                    >
                      <span className="min-w-0 break-words">{name}</span>
                      <span className="tabular-nums">
                        <span className="sr-only">, groups: </span>
                        {groups}
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
    </section>
  );
}
