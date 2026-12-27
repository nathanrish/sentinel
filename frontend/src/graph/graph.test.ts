import { describe, expect, it } from "vitest";
import type { GraphLink, GraphNeighbours, GraphNode } from "../api/client";
import { layOut, position } from "./layout";
import { basisOf, buildGraph, describeLink, idOf } from "./model";

const cve: GraphNode = { type: "vulnerability", key: "CVE-2026-1001", name: "Acme flaw" };
const technique: GraphNode = { type: "technique", key: "T1190", name: "Exploit" };
const group = (number: number): GraphNode => ({
  type: "group",
  key: `G${number}`,
  name: `Group ${number}`,
});

const link = (node: GraphNode, changes: Partial<GraphLink> = {}): GraphLink => ({
  relation: "uses",
  direction: "incoming",
  node,
  reviews: [],
  statements: [],
  ...changes,
});

const around = (node: GraphNode, links: GraphLink[], total = links.length): GraphNeighbours => ({
  known_at: null,
  node,
  sections: links[0] ? [{ type: links[0].node.type, links, total, cut: total > links.length }] : [],
});

const start = around(cve, [
  link(technique, { relation: "exploitation_technique", direction: "outgoing" }),
  link(technique, { relation: "primary_impact", direction: "outgoing" }),
]);

describe("graph", () => {
  it("joins the links of two nodes in one line, also when seen from the other end", () => {
    const back = around(technique, [link(cve, { relation: "exploitation_technique" })]);
    const { edges } = buildGraph(start, new Map([[idOf(technique), back]]));
    expect(edges).toHaveLength(1);
    expect(edges[0]?.links.map(({ relation }) => relation)).toEqual([
      "exploitation_technique",
      "primary_impact",
    ]);
  });

  it("gives each node one place, whatever the order in which nodes were opened", () => {
    const opened = new Map([
      [idOf(group(1)), around(group(1), [link(group(2))])],
      [idOf(technique), around(technique, [link(group(1)), link(group(2))])],
    ]);
    const { nodes, edges } = buildGraph(start, opened);
    expect([...nodes.keys()].sort()).toEqual([cve, group(1), group(2), technique].map(idOf).sort());
    expect(edges.filter(({ inTree }) => !inTree).map(({ from, to }) => [from.key, to.key])).toEqual(
      [["G1", "G2"]],
    );
  });

  it("leaves out an opened node that nothing leads to", () => {
    const opened = new Map([[idOf(group(9)), around(group(9), [link(group(8))])]]);
    expect(buildGraph(start, opened).nodes.size).toBe(2);
  });

  it("[G4-02.4] keeps count of the links that a cut list lacks", () => {
    const { root } = buildGraph(around(technique, [link(group(1))], 48), new Map());
    expect(root.children.at(-1)).toMatchObject({ type: "group", count: 47 });
  });

  it("describes a link with the one that acts first", () => {
    expect(describeLink(technique, link(group(1)))).toBe("Group 1 uses Exploit");
  });

  it("names the strongest basis, and none when no source states the link", () => {
    const statement = {
      source_name: "A",
      text: "",
      evidence: [],
      known_since: "2026-12-24T09:00:00Z",
    };
    const inferred = { ...statement, classification: "inferred" as const };
    const observed = { ...statement, classification: "observed" as const };
    expect(basisOf([link(cve, { statements: [inferred, observed] })])).toBe("observed");
    expect(basisOf([link(cve)])).toBe("names");
  });
});

describe("layout", () => {
  it.each([1, 5, 50, 200])("keeps the labels of %i groups and their links apart", (count) => {
    const groups = Array.from({ length: count }, (_, index) => link(group(index)));
    const opened = new Map([
      [idOf(technique), around(technique, groups)],
      [
        idOf(group(0)),
        around(
          group(0),
          Array.from({ length: 40 }, (_, index) => link(group(1000 + index))),
        ),
      ],
    ]);
    const graph = buildGraph(start, opened);
    const { spots, extent } = layOut(graph);
    const points = [...spots.values()].map(position);
    expect(points).toHaveLength(graph.nodes.size);
    for (const [index, [x, y]] of points.entries()) {
      expect(Math.hypot(x, y)).toBeLessThan(extent);
      for (const [otherX, otherY] of points.slice(index + 1)) {
        expect(Math.hypot(x - otherX, y - otherY)).toBeGreaterThan(18);
      }
    }
  });
});
