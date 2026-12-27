import type { Graph, MissingNodes, PlacedNode } from "./model";

const FULL_TURN = 2 * Math.PI;
/** Room along the circle for one line of text. */
const ROW = 20;
const FIRST_RING = 150;
/** The widest part of the circle that a branch gets without needing it. */
const WIDEST = 0.85 * Math.PI;
/** Room for a label between two rings. */
export const RING = 195;

export type TreeItem = PlacedNode | MissingNodes;
export const isPlaced = (item: TreeItem): item is PlacedNode => "node" in item;

export interface Spot {
  item: TreeItem;
  /** Clockwise from the top, in radians. */
  angle: number;
  radius: number;
}

const typeOf = (item: TreeItem) => (isPlaced(item) ? item.node.type : item.type);
const childrenOf = (item: TreeItem) => (isPlaced(item) ? item.children : []);

const depthOf = (item: TreeItem): number =>
  Math.max(0, ...childrenOf(item).map((child) => 1 + depthOf(child)));

/**
 * Put the start in the centre and each further step on a wider ring. Each branch gets the part of the circle that its
 * labels need. What is left over is shared out, but no branch reaches around the centre because of it.
 */
export function layOut({ root }: Graph): { spots: Map<string, Spot>; extent: number } {
  let first = FIRST_RING;
  const radiusAt = (depth: number) => (depth === 0 ? 0 : first + (depth - 1) * RING);
  while (angleOfAll(root, 0, radiusAt) > FULL_TURN) {
    first *= 1.1;
  }

  const spots = new Map<string, Spot>();
  function place(item: TreeItem, depth: number, start: number, sector: number) {
    spots.set(item.id, { item, angle: start + sector / 2, radius: radiusAt(depth) });
    const children = childrenOf(item);
    const needs = children.map((_, index) => angleOf(children, index, depth + 1, radiusAt));
    let from = start;
    shareOut(needs, sector).forEach((share, index) => {
      place(children[index] as TreeItem, depth + 1, from, share);
      from += share;
    });
  }
  place(root, 0, 0, FULL_TURN);
  return { spots, extent: radiusAt(depthOf(root)) + RING };
}

type RadiusAt = (depth: number) => number;

/** The angle that a node and all beyond it need, so that no two labels touch. */
function angleOf(siblings: TreeItem[], index: number, depth: number, radiusAt: RadiusAt): number {
  const item = siblings[index] as TreeItem;
  const before = siblings[index - 1];
  // A small gap sets the types apart.
  const rows = before && typeOf(before) !== typeOf(item) ? 1.6 : 1;
  return Math.max((rows * ROW) / radiusAt(depth), angleOfAll(item, depth, radiusAt));
}

function angleOfAll(item: TreeItem, depth: number, radiusAt: RadiusAt): number {
  const children = childrenOf(item);
  return children.reduce((sum, _, index) => sum + angleOf(children, index, depth + 1, radiusAt), 0);
}

function shareOut(needs: number[], sector: number): number[] {
  const total = needs.reduce((sum, need) => sum + need, 0);
  const isWide = (need: number) => need * (sector / total) > WIDEST;
  const wide = needs.filter(isWide).reduce((sum, need) => sum + Math.max(need, WIDEST), 0);
  const others = needs.filter((need) => !isWide(need)).reduce((sum, need) => sum + need, 0);
  if (others === 0 || others > sector - wide) {
    return needs.map((need) => need * (sector / total));
  }
  return needs.map((need) =>
    isWide(need) ? Math.max(need, WIDEST) : need * ((sector - wide) / others),
  );
}

type Point = [x: number, y: number];
/** A Bézier curve: its start, two control points and its end. */
export type Curve = [Point, Point, Point, Point];

const at = (angle: number, radius: number): Point => [
  radius * Math.sin(angle),
  -radius * Math.cos(angle),
];

export const position = ({ angle, radius }: Spot): Point => at(angle, radius);

export function branch(from: Spot, to: Spot): Curve {
  const middle = (from.radius + to.radius) / 2;
  // The centre has no direction of its own.
  const start = from.radius === 0 ? to.angle : from.angle;
  return [position(from), at(start, middle), at(to.angle, middle), position(to)];
}

/** A line between two branches, bent towards the centre. */
export function crossing(from: Spot, to: Spot): Curve {
  return [
    position(from),
    at(from.angle, from.radius * 0.45),
    at(to.angle, to.radius * 0.45),
    position(to),
  ];
}

export function pathOf(curve: Curve): string {
  const [start, ...others] = curve.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`);
  return `M${start}C${others.join(" ")}`;
}

/** The point halfway along a curve. */
export function middleOf([start, first, second, end]: Curve): Point {
  const along = (axis: 0 | 1) => (start[axis] + 3 * (first[axis] + second[axis]) + end[axis]) / 8;
  return [along(0), along(1)];
}
