import { keepPreviousData, useQueries, useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { ApiError, api, type GraphNeighbours, type GraphNode, type NodeType } from "../api/client";
import { NewestAttackNotice } from "../components/AttackRelease";
import { QueryState } from "../components/QueryState";
import { SourceNotice } from "../components/SourceNotice";
import { type Exploration, GraphTables, Legend, SelectedEdge } from "../graph/GraphDetails";
import { GraphMap } from "../graph/GraphMap";
import { buildGraph, idOf, isNodeType, labelOf, NODE_TYPES, pageOf, parseId } from "../graph/model";
import { NotFoundPage } from "./NotFoundPage";

const LIMITS = [5, 10, 25, 50];
const MOST_OPEN = 8;

export function GraphPage() {
  const { type = "", key = "" } = useParams();
  return isNodeType(type) ? (
    <Explorer key={`${type} ${key}`} type={type} nodeKey={key} />
  ) : (
    <NotFoundPage />
  );
}

function neighboursQuery(type: NodeType, key: string, limit: number) {
  return {
    queryKey: ["graph", type, key, limit],
    queryFn: ({ signal }: { signal: AbortSignal }) => api.graph(type, key, limit, signal),
    retry: (failures: number, error: Error) => failures < 2 && !(error instanceof ApiError),
    placeholderData: keepPreviousData,
  };
}

/** The opened nodes and the length of lists live in the address, so a view can be shared. */
function useView() {
  const [params, setParams] = useSearchParams();
  const requested = Number(params.get("limit"));
  const limit = LIMITS.includes(requested) ? requested : (LIMITS[0] as number);
  const opened = [...new Set(params.getAll("open"))].slice(0, MOST_OPEN);
  function change(next: { opened?: string[]; limit?: number }) {
    const result = new URLSearchParams();
    const size = next.limit ?? limit;
    if (size !== LIMITS[0]) {
      result.set("limit", String(size));
    }
    for (const id of next.opened ?? opened) {
      result.append("open", id);
    }
    setParams(result);
  }
  return { limit, opened, change };
}

function Explorer({ type, nodeKey }: { type: NodeType; nodeKey: string }) {
  const { limit, opened, change } = useView();
  const query = useQuery(neighboursQuery(type, nodeKey, limit));
  const nodes = opened.flatMap((id) => {
    const node = parseId(id);
    return node ? [{ id, ...node }] : [];
  });
  const steps = useQueries({
    queries: nodes.map((node) => neighboursQuery(node.type, node.key, limit)),
    combine: (results) => ({
      loaded: results.map(({ data }) => data),
      loading: results.some(({ isPending }) => isPending),
      failure: results.find(({ isError }) => isError)?.error,
    }),
  });
  const found = new Map(
    nodes.flatMap(({ id }, index) => {
      const data = steps.loaded[index];
      return data ? [[id, data] as const] : [];
    }),
  );
  return (
    <>
      <SourceNotice />
      <Link to="/graph" className="text-link underline-offset-4 hover:underline">
        Start from something else
      </Link>
      <div className="mt-4">
        <QueryState query={query} loadingLabel={`Loading the links of ${nodeKey}…`}>
          {(start) => (
            <>
              <div className="flex flex-wrap items-end justify-between gap-4">
                <Heading node={start.node} />
                <label className="grid gap-1">
                  <span className="text-sm text-muted">Links of each type</span>
                  <select
                    value={limit}
                    onChange={(event) => change({ limit: Number(event.target.value) })}
                    className="field"
                  >
                    {LIMITS.map((value) => (
                      <option key={value} value={value}>
                        Up to {value}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {steps.failure && (
                <p role="alert" className="mt-4 rounded-xl border border-critical/50 bg-panel p-4">
                  Some links could not be loaded: {steps.failure.message}
                </p>
              )}
              <p role="status" className="sr-only">
                {steps.loading ? "Loading more links…" : ""}
              </p>
              <View
                start={start}
                found={found}
                opened={opened}
                setOpened={(ids) => change({ opened: ids })}
              />
            </>
          )}
        </QueryState>
      </div>
    </>
  );
}

function Heading({ node }: { node: GraphNode }) {
  const page = pageOf(node);
  const label = labelOf(node);
  return (
    <div className="min-w-0">
      <p className="text-muted">
        {NODE_TYPES[node.type].one}
        {page && node.type !== "vulnerability" && ` ${node.key}`}
      </p>
      <h1 className="break-words text-3xl font-semibold">
        {page ? (
          <Link to={page} className="underline-offset-4 hover:underline">
            {label}
          </Link>
        ) : (
          label
        )}
      </h1>
      {label !== node.name && <p className="mt-1 text-lg text-muted">{node.name}</p>}
    </div>
  );
}

interface ViewProps {
  start: GraphNeighbours;
  found: Map<string, GraphNeighbours>;
  opened: string[];
  setOpened: (ids: string[]) => void;
}

function View({ start, found, opened, setOpened }: ViewProps) {
  const [selectedId, setSelectedId] = useState<string>();
  // The map is new at each render, but its contents are not.
  // biome-ignore lint/correctness/useExhaustiveDependencies: compared by contents
  const graph = useMemo(() => buildGraph(start, found), [start, ...pad([...found.values()])]);
  const selected = graph.edges.find(({ id }) => id === selectedId);

  const exploration: Exploration = {
    isOpen: (node) => opened.includes(idOf(node)),
    toggle: (node) => {
      const id = idOf(node);
      if (!opened.includes(id)) {
        setOpened([...opened.slice(1 - MOST_OPEN), id]);
        return;
      }
      // What was reached only through this node closes with it.
      const rest = new Map([...found].filter(([other]) => other !== id));
      const { nodes } = buildGraph(start, rest);
      setOpened(opened.filter((other) => other !== id && nodes.has(other)));
    },
  };

  if (graph.edges.length === 0) {
    return (
      <p className="mt-6 max-w-3xl">
        No source that SENTINEL collects links this to a vendor, product or technique. That does not
        mean that no link exists.
      </p>
    );
  }
  const attack = [...graph.nodes.values()].some(
    ({ node }) => !["vulnerability", "vendor", "product"].includes(node.type),
  );
  return (
    <>
      <p className="mt-3 max-w-3xl text-muted">
        Each line is one link, with its own evidence. Two lines in a row prove nothing about their
        ends: a group that uses a technique need not have used a CVE that is exploited with it.
      </p>
      <div className="mt-5 panel overflow-hidden">
        <div className="border-b border-line px-5 py-3">
          <Legend graph={graph} />
        </div>
        <div className="xl:grid xl:grid-cols-[minmax(0,1fr)_21rem]">
          <GraphMap
            graph={graph}
            selected={selected}
            onSelect={(edge) => setSelectedId(edge?.id)}
          />
          <div className="border-line p-5 max-xl:border-t xl:max-h-[42rem] xl:overflow-y-auto xl:border-l">
            {selected ? (
              <SelectedEdge edge={selected} exploration={exploration} />
            ) : (
              <p className="text-muted">
                Select a line or a node to read the evidence for its link, and to go on from there.
              </p>
            )}
          </div>
        </div>
      </div>
      <details className="mt-5">
        <summary className="text-link">Show as a table</summary>
        <GraphTables graph={graph} exploration={exploration} />
      </details>
      {attack && <NewestAttackNotice />}
    </>
  );
}

/** A list of dependencies must keep its length. */
const pad = (items: GraphNeighbours[]) =>
  Array.from({ length: MOST_OPEN }, (_, index) => items[index]);
