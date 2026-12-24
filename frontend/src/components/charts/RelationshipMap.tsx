import { Link } from "react-router";
import type { AttackRelation } from "../../api/client";
import { attackPath } from "../../attack";
import { formatCount } from "../../format";
import { useWidth } from "./useSize";

const ROW = 38;
const LABEL_WIDTH = 230;
const SUBJECT_WIDTH = 180;

interface Props {
  subject: string;
  /** The relationships on the current page of the list. */
  items: AttackRelation[];
  total: number;
  version: string | undefined;
}

/** The listed relationships as a map. Arrows run from the one that acts to its object. */
export function RelationshipMap({ subject, items, total, version }: Props) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const wide = width >= 2 * LABEL_WIDTH + SUBJECT_WIDTH + 80;
  const half = Math.ceil(items.length / 2);
  const sides = wide ? [items.slice(0, half), items.slice(half)] : [[], items];
  const height = Math.max(...sides.map(({ length }) => length), 3) * ROW;
  const subjectWidth = wide ? SUBJECT_WIDTH : Math.min(width * 0.3, SUBJECT_WIDTH);
  const labelWidth = wide ? LABEL_WIDTH : Math.min(width * 0.52, LABEL_WIDTH);
  const centre = wide ? width / 2 : subjectWidth / 2;

  return (
    <figure className="panel p-5">
      <figcaption className="mb-4 text-sm text-muted">
        {items.length < total
          ? `Map of the ${items.length} relationships listed below, of ${formatCount(total)} in all. Page through the list to see the others.`
          : "Map of the relationships listed below."}{" "}
        Each arrow starts at the one that acts.
      </figcaption>
      <div ref={ref} className="relative" style={{ height }}>
        <svg
          aria-hidden="true"
          width={width}
          height={height}
          className="absolute inset-0 fill-none"
        >
          <defs>
            <marker
              id="arrow"
              viewBox="0 0 8 8"
              refX="7"
              refY="4"
              markerWidth="7"
              markerHeight="7"
              orient="auto-start-reverse"
            >
              <path d="M0 0L8 4L0 8Z" className="fill-volume" />
            </marker>
          </defs>
          {sides.flatMap((side, index) => {
            const direction = index === 0 ? -1 : 1;
            const from = centre + (direction * subjectWidth) / 2;
            const to = index === 0 ? labelWidth : width - labelWidth;
            return side.map((item, row) => {
              const y = rowMiddle(row, side.length, height);
              const bend = (to - from) / 2;
              const outgoing = item.direction === "outgoing";
              return (
                <path
                  key={keyOf(item)}
                  d={`M${from} ${height / 2}C${from + bend} ${height / 2} ${to - bend} ${y} ${to} ${y}`}
                  className="stroke-volume/60"
                  strokeWidth={1.5}
                  markerStart={outgoing ? undefined : "url(#arrow)"}
                  markerEnd={outgoing ? "url(#arrow)" : undefined}
                />
              );
            });
          })}
        </svg>
        <p
          className="absolute -translate-x-1/2 -translate-y-1/2 break-words rounded-xl bg-volume px-3 py-3 text-center font-semibold text-canvas"
          style={{ left: centre, top: height / 2, width: subjectWidth }}
        >
          {subject}
        </p>
        <ul aria-label="Map">
          {sides.flatMap((side, index) =>
            side.map((item, row) => (
              <li
                key={keyOf(item)}
                className={`absolute -translate-y-1/2 ${index === 0 ? "left-0" : "right-0"}`}
                style={{ top: rowMiddle(row, side.length, height), width: labelWidth }}
              >
                <Link
                  to={attackPath(item.other.kind, item.other.attack_id, version)}
                  title={item.other.name}
                  className="block truncate rounded-md border border-line bg-raised px-2.5 py-1 text-sm hover:border-volume"
                >
                  {item.other.name}
                </Link>
              </li>
            )),
          )}
        </ul>
      </div>
    </figure>
  );
}

const keyOf = ({ type, direction, other }: AttackRelation) =>
  `${type} ${direction} ${other.attack_id}`;
const rowMiddle = (row: number, rows: number, height: number) =>
  height / 2 + (row - (rows - 1) / 2) * ROW;
