import { hierarchy, treemap } from "d3-hierarchy";
import { useState } from "react";
import { exploitedColour } from "../../colours";
import { formatQuantity, formatShare } from "../../format";
import type { Group } from "../../overview/data";
import { Tooltip } from "./Tooltip";
import { useWidth } from "./useSize";

interface Props {
  groups: Group[];
  height: number;
  /** Makes each tile a button. */
  onSelect?: (name: string) => void;
}

interface Tile extends Partial<Group> {
  children?: Group[];
}

const SHOWN = 28;

/** Names by number of exploited CVEs. The colour is the share with known ransomware use. */
export function VendorMap({ groups, height, onSelect }: Props) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hovered, setHovered] = useState<string>();
  const shown = groups.slice(0, SHOWN);
  const root = hierarchy<Tile>({ children: shown })
    .sum(({ count = 0 }) => count)
    .sort((a, b) => (b.value ?? 0) - (a.value ?? 0));
  const tiles = treemap<Tile>().size([width, height]).paddingInner(2).round(true)(root).leaves();
  const current = tiles.find(({ data }) => data.name === hovered);

  return (
    <div ref={ref} className="relative" style={{ height }}>
      {tiles.map(({ data, x0, x1, y0, y1 }) => {
        const { name = "", count = 0, ransomware = 0 } = data;
        const [tileWidth, tileHeight] = [x1 - x0, y1 - y0];
        const share = ransomware / count;
        const label = `${name}, ${formatQuantity(count, "exploited CVE")}, ${formatShare(share)} with known ransomware use`;
        const common = {
          className:
            "absolute overflow-hidden rounded-[3px] p-1.5 text-left align-top leading-tight outline-offset-0 hover:brightness-125 focus-visible:z-10",
          style: {
            left: x0,
            top: y0,
            width: tileWidth,
            height: tileHeight,
            background: exploitedColour(share),
            // White text has too little contrast on the lightest step.
            color: share > 0.72 ? "#060818" : "#ffffff",
          },
          onPointerEnter: () => setHovered(name),
          onPointerLeave: () => setHovered(undefined),
        };
        // About seven pixels per letter at this size.
        const fits = tileHeight > 26 && tileWidth > Math.min(name.length * 7 + 12, 130);
        // Most tiles are too small for their text, so the full text is for screen readers.
        const content = (
          <>
            <span className="sr-only">{label}</span>
            {fits && (
              <span aria-hidden="true" className="block truncate text-sm font-medium">
                {name}
              </span>
            )}
            {fits && tileHeight > 44 && (
              <span
                aria-hidden="true"
                className={
                  tileHeight > 90 && tileWidth > 90 ? "figure block text-2xl" : "block text-sm"
                }
              >
                {count}
              </span>
            )}
          </>
        );
        return onSelect ? (
          <button
            key={name}
            type="button"
            onClick={() => onSelect(name)}
            onFocus={() => setHovered(name)}
            onBlur={() => setHovered(undefined)}
            {...common}
          >
            {content}
          </button>
        ) : (
          <div key={name} {...common}>
            {content}
          </div>
        );
      })}
      {current && (
        <Tooltip x={(current.x0 + current.x1) / 2} y={(current.y0 + current.y1) / 2} within={width}>
          <strong className="block">{current.data.name}</strong>
          <span className="block">{formatQuantity(current.data.count ?? 0, "exploited CVE")}</span>
          <span className="block text-muted">
            {current.data.ransomware} with known ransomware use
          </span>
        </Tooltip>
      )}
    </div>
  );
}

export const SHOWN_GROUPS = SHOWN;
