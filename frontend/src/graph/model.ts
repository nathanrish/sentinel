import type { GraphLink, GraphNeighbours, GraphNode, NodeType } from "../api/client";
import { attackPath } from "../attack";

export const NODE_TYPES: Record<NodeType, { one: string; many: string }> = {
  vulnerability: { one: "CVE", many: "CVEs" },
  vendor: { one: "Vendor", many: "Vendors" },
  product: { one: "Product", many: "Products" },
  technique: { one: "Technique", many: "Techniques" },
  group: { one: "Group", many: "Groups" },
  software: { one: "Software", many: "Software" },
  campaign: { one: "Campaign", many: "Campaigns" },
  mitigation: { one: "Mitigation", many: "Mitigations" },
};

export const isNodeType = (value: string): value is NodeType => Object.hasOwn(NODE_TYPES, value);

/** Unique across types, and readable in an address. */
export const idOf = ({ type, key }: Pick<GraphNode, "type" | "key">) => `${type}:${key}`;

export function parseId(id: string): Pick<GraphNode, "type" | "key"> | undefined {
  const [type = "", key] = id.split(":");
  return isNodeType(type) && key ? { type, key } : undefined;
}

export const labelOf = (node: GraphNode) => (node.type === "vulnerability" ? node.key : node.name);

export const graphPath = ({ type, key }: Pick<GraphNode, "type" | "key">) =>
  `/graph/${type}/${key}`;

/** The page with everything about a node. Vendors and products have none. */
export function pageOf({ type, key }: GraphNode): string | undefined {
  if (type === "vendor" || type === "product") {
    return undefined;
  }
  return type === "vulnerability" ? `/vulnerabilities/${key}` : attackPath(type, key, undefined);
}

/** Where a link comes from, strongest first. "names" is a link that follows from how a product is named. */
export const BASES = ["observed", "source_claim", "analyst", "inferred", "names"] as const;
export type Basis = (typeof BASES)[number];

export const BASIS_LABELS: Record<Basis, string> = {
  observed: "Observed",
  source_claim: "Stated by a source",
  analyst: "Analyst judgement",
  inferred: "Inferred",
  names: "From the product's name",
};

export function basisOf(links: GraphLink[]): Basis {
  const found = new Set<Basis>(
    links.flatMap(({ statements }) => statements.map(({ classification }) => classification)),
  );
  return BASES.find((basis) => found.has(basis)) ?? "names";
}

/** True when an analyst's standing verdict is that one of the links does not hold. */
export const isDisputed = (links: GraphLink[]) =>
  links.some(({ reviews }) => reviews.some(({ verdict }) => verdict === "disputed"));

const VERBS: Record<GraphLink["relation"], (from: string, to: string) => string> = {
  affects: (from, to) => `${from} affects ${to}`,
  exploitation_technique: (from, to) => `${from} is exploited with ${to}`,
  primary_impact: (from, to) => `Exploiting ${from} leads to ${to}`,
  secondary_impact: (from, to) => `Exploiting ${from} can go on to ${to}`,
  uses: (from, to) => `${from} uses ${to}`,
  mitigates: (from, to) => `${from} mitigates ${to}`,
  "attributed-to": (from, to) => `${from} is attributed to ${to}`,
  made_by: (from, to) => `${from} is a product of ${to}`,
};

/** A link in words, with the node that acts first. */
export function describeLink(asked: GraphNode, { relation, direction, node }: GraphLink): string {
  const [from, to] = direction === "outgoing" ? [asked, node] : [node, asked];
  return VERBS[relation](labelOf(from), labelOf(to));
}

/** Everything that links two nodes. */
export interface Edge {
  id: string;
  from: GraphNode;
  to: GraphNode;
  /** As listed for `from`. */
  links: GraphLink[];
  /** False when both ends already had a place, so the line crosses the tree. */
  inTree: boolean;
}

export interface PlacedNode {
  id: string;
  node: GraphNode;
  children: (PlacedNode | MissingNodes)[];
  open: boolean;
}

/** Stands for the links that were left out of a long list. */
export interface MissingNodes {
  id: string;
  /** The node whose list was cut. */
  parent: string;
  type: NodeType;
  count: number;
}

export interface Graph {
  root: PlacedNode;
  nodes: Map<string, PlacedNode>;
  edges: Edge[];
}

/** Grow a tree from the start node by the neighbours of each opened node. Each node has one place in it. */
export function buildGraph(
  start: GraphNeighbours,
  opened: ReadonlyMap<string, GraphNeighbours>,
): Graph {
  const root: PlacedNode = { id: idOf(start.node), node: start.node, children: [], open: false };
  const nodes = new Map([[root.id, root]]);
  const edges = new Map<string, Edge>();

  function expand(place: PlacedNode, { sections }: GraphNeighbours) {
    place.open = true;
    for (const { type, links, total } of sections) {
      for (const link of links) {
        const id = idOf(link.node);
        const pair = [place.id, id].sort().join(" ");
        const known = edges.get(pair);
        if (known) {
          // Seen from its other end, the same link is listed again.
          if (known.from === place.node) {
            known.links.push(link);
          }
          continue;
        }
        const inTree = !nodes.has(id);
        if (inTree) {
          const child: PlacedNode = { id, node: link.node, children: [], open: false };
          nodes.set(id, child);
          place.children.push(child);
        }
        const to = nodes.get(id)?.node ?? link.node;
        edges.set(pair, { id: pair, from: place.node, to, links: [link], inTree });
      }
      if (total > links.length) {
        place.children.push({
          id: `${place.id} ${type}`,
          parent: place.id,
          type,
          count: total - links.length,
        });
      }
    }
  }

  expand(root, start);
  // A node can only be opened once it has a place, whatever the order in the address.
  let waiting = [...opened];
  for (let before = -1; waiting.length !== before; ) {
    before = waiting.length;
    waiting = waiting.filter(([id, neighbours]) => {
      const place = nodes.get(id);
      if (place && !place.open) {
        expand(place, neighbours);
      }
      return !place;
    });
  }
  return { root, nodes, edges: [...edges.values()] };
}
