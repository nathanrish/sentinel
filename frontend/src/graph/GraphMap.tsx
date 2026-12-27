import { Minus, Plus, TriangleAlert } from "lucide-react";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { useWidth } from "../components/charts/useSize";
import { formatCount } from "../format";
import {
  branch,
  crossing,
  isPlaced,
  layOut,
  middleOf,
  pathOf,
  position,
  type Spot,
} from "./layout";
import { basisOf, type Edge, type Graph, idOf, isDisputed, labelOf, NODE_TYPES } from "./model";
import { LINE_STYLES, NODE_STYLES } from "./styles";

const LABEL_LENGTH = 27;
const SMALLEST_FIT = 0.7;
const ZOOMS = [0.5, 0.65, 0.8, 1, 1.25, 1.6];

const shorten = (text: string) =>
  text.length > LABEL_LENGTH ? `${text.slice(0, LABEL_LENGTH - 1).trimEnd()}…` : text;

interface Props {
  graph: Graph;
  selected: Edge | undefined;
  onSelect: (edge: Edge | undefined) => void;
}

/** The graph for the pointer. The table beside it has the same data and actions for everyone else. */
export function GraphMap({ graph, selected, onSelect }: Props) {
  const [frame, width] = useWidth<HTMLDivElement>();
  const scroller = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState<number>();
  const { spots, extent } = useMemo(() => layOut(graph), [graph]);
  const scale = zoom ?? Math.min(1, Math.max(SMALLEST_FIT, width / (2 * extent)));
  const size = 2 * extent * scale;

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new size needs a new centre
  useLayoutEffect(() => {
    const element = scroller.current;
    if (element) {
      element.scrollLeft = (element.scrollWidth - element.clientWidth) / 2;
      element.scrollTop = (element.scrollHeight - element.clientHeight) / 2;
    }
  }, [size, width]);

  const arrivals = new Map(
    graph.edges.filter(({ inTree }) => inTree).map((edge) => [idOf(edge.to), edge]),
  );
  const step = (direction: 1 | -1) => {
    const sorted = direction === 1 ? ZOOMS : ZOOMS.toReversed();
    setZoom(sorted.find((value) => (value - scale) * direction > 0.01) ?? scale);
  };

  return (
    <div ref={frame} className="relative">
      <div className="absolute top-3 right-3 z-10 flex gap-1">
        <ZoomButton label="Zoom out" icon={Minus} onClick={() => step(-1)} />
        <ZoomButton label="Zoom in" icon={Plus} onClick={() => step(1)} />
      </div>
      <section
        ref={scroller}
        aria-label="Map"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: a scrolling area must be reachable by keyboard
        tabIndex={0}
        className="h-[26rem] overflow-auto sm:h-[42rem]"
      >
        <svg
          aria-hidden="true"
          width={size}
          height={size}
          viewBox={`${-extent} ${-extent} ${2 * extent} ${2 * extent}`}
          className="mx-auto block fill-none"
        >
          <Rings spots={spots} />
          {[...spots.values()].map((spot) => {
            const parent = isPlaced(spot.item) ? undefined : spots.get(spot.item.parent);
            return (
              parent && (
                <path key={spot.item.id} d={pathOf(branch(parent, spot))} className="stroke-line" />
              )
            );
          })}
          {graph.edges.map((edge) => (
            <EdgeLine
              key={edge.id}
              edge={edge}
              from={spots.get(idOf(edge.from))}
              to={spots.get(idOf(edge.to))}
              selected={edge === selected}
              onSelect={() => onSelect(edge)}
            />
          ))}
          {[...spots.values()].map((spot) => (
            <NodeMark
              key={spot.item.id}
              spot={spot}
              selected={selected !== undefined && arrivals.get(spot.item.id) === selected}
              onSelect={() => onSelect(arrivals.get(spot.item.id))}
            />
          ))}
        </svg>
      </section>
    </div>
  );
}

function ZoomButton(props: { label: string; icon: typeof Plus; onClick: () => void }) {
  return (
    <button type="button" aria-label={props.label} onClick={props.onClick} className="field px-2">
      <props.icon aria-hidden="true" className="size-4" />
    </button>
  );
}

function Rings({ spots }: { spots: Map<string, Spot> }) {
  const radii = new Set([...spots.values()].map(({ radius }) => radius).filter(Boolean));
  return [...radii].map((radius) => (
    <circle key={radius} r={radius} className="stroke-line/60" strokeWidth={1} />
  ));
}

interface EdgeLineProps {
  edge: Edge;
  from: Spot | undefined;
  to: Spot | undefined;
  selected: boolean;
  onSelect: () => void;
}

function EdgeLine({ edge, from, to, selected, onSelect }: EdgeLineProps) {
  if (!from || !to) {
    return null;
  }
  const curve = edge.inTree ? branch(from, to) : crossing(from, to);
  const path = pathOf(curve);
  const basis = basisOf(edge.links);
  const colour = selected ? "stroke-ink" : edge.inTree ? "stroke-volume/60" : "stroke-link/80";
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the table offers the same to the keyboard
    <g onClick={onSelect} className="group cursor-pointer">
      <path d={path} className="stroke-transparent" strokeWidth={12} />
      <path
        d={path}
        data-testid="edge"
        data-basis={basis}
        className={`${colour} group-hover:stroke-ink`}
        {...LINE_STYLES[basis]}
      />
      {isDisputed(edge.links) && <DisputeMark at={middleOf(curve)} />}
    </g>
  );
}

function DisputeMark({ at: [x, y] }: { at: [number, number] }) {
  return (
    <g transform={`translate(${x} ${y})`} data-testid="disputed" className="text-warning">
      <title>Disputed by an analyst</title>
      <circle r={12} className="fill-canvas" />
      <TriangleAlert x={-9} y={-10} width={18} height={18} />
    </g>
  );
}

function NodeMark(props: { spot: Spot; selected: boolean; onSelect: () => void }) {
  const { spot, selected, onSelect } = props;
  const { item, angle, radius } = spot;
  const [x, y] = position(spot);
  const flipped = angle > Math.PI;
  const turn = (angle * 180) / Math.PI - (flipped ? 270 : 90);
  const label = {
    className: "text-[13px] [paint-order:stroke] stroke-canvas stroke-[4px]",
    dominantBaseline: "central" as const,
    textAnchor: flipped ? ("end" as const) : ("start" as const),
    transform: `rotate(${turn})`,
  };
  if (!isPlaced(item)) {
    const text = `${formatCount(item.count)} more ${NODE_TYPES[item.type].many}`;
    return (
      <g transform={`translate(${x} ${y})`} data-testid="missing">
        <circle r={4} className="fill-muted" />
        <text {...label} x={flipped ? -10 : 10} className={`${label.className} fill-muted`}>
          {text}
        </text>
      </g>
    );
  }
  const { node, open } = item;
  const { icon: Icon, ring, ink } = NODE_STYLES[node.type];
  const start = radius === 0;
  const size = start ? 30 : open ? 15 : 11;
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the table offers the same to the keyboard
    <g
      transform={`translate(${x} ${y})`}
      onClick={onSelect}
      data-testid="node"
      className={`group ${start ? "" : "cursor-pointer"} ${ink}`}
    >
      <title>{`${NODE_TYPES[node.type].one} ${node.key === node.name ? "" : node.name}`}</title>
      {selected && <circle r={size + 5} className="stroke-ink" strokeWidth={1.5} />}
      <circle
        r={size}
        className={`${ring} ${open ? "fill-raised" : "fill-panel"} group-hover:fill-raised`}
        strokeWidth={start ? 3 : open ? 2.5 : 1.5}
      />
      <Icon x={-size * 0.55} y={-size * 0.55} width={size * 1.1} height={size * 1.1} />
      {start ? (
        <text
          y={size + 18}
          textAnchor="middle"
          className="fill-ink stroke-canvas stroke-[5px] text-base font-semibold [paint-order:stroke]"
        >
          {shorten(labelOf(node))}
        </text>
      ) : (
        <text
          {...label}
          x={flipped ? -size - 7 : size + 7}
          className={`${label.className} fill-ink group-hover:fill-link ${open || selected ? "font-semibold" : ""}`}
        >
          {shorten(labelOf(node))}
        </text>
      )}
    </g>
  );
}
