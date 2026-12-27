import { keepPreviousData, useQueries, useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { ApiError, api, type GraphNeighbours, type GraphNode, type NodeType } from "../api/client";
import { NewestAttackNotice } from "../components/AttackRelease";
import { QueryState } from "../components/QueryState";
import { SourceNotice } from "../components/SourceNotice";
import { formatDate } from "../format";
import { type Exploration, GraphTables, Legend, SelectedEdge } from "../graph/GraphDetails";
import { GraphMap } from "../graph/GraphMap";
import {
  buildGraph,
  graphPath,
  idOf,
  isNodeType,
  labelOf,
  NODE_TYPES,
  pageOf,
  parseId,
} from "../graph/model";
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

function neighboursQuery(
  node: Pick<GraphNode, "type" | "key">,
  limit: number,
  on: string | undefined,
) {
  return {
    queryKey: ["graph", node.type, node.key, limit, on],
    queryFn: ({ signal }: { signal: AbortSignal }) => api.graph(node, { limit, on }, signal),
    retry: (failures: number, error: Error) => failures < 2 && !(error instanceof ApiError),
    placeholderData: keepPreviousData,
  };
}

const isDay = (value: string) =>
  /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value));

/** The opened nodes, the length of lists and the date live in the address, so a view can be shared. */
function useView() {
  const [params, setParams] = useSearchParams();
  const requested = Number(params.get("limit"));
  const limit = LIMITS.includes(requested) ? requested : (LIMITS[0] as number);
  const opened = [...new Set(params.getAll("open"))].slice(0, MOST_OPEN);
  const day = params.get("on") ?? "";
  const on = isDay(day) ? day : undefined;
  /** The settings without the opened nodes, for a view that starts elsewhere. */
  function settings(next: { limit?: number; on?: string }) {
    const result = new URLSearchParams();
    const size = next.limit ?? limit;
    if (size !== LIMITS[0]) {
      result.set("limit", String(size));
    }
    const date = "on" in next ? next.on : on;
    if (date) {
      result.set("on", date);
    }
    return result;
  }
  function change(next: { opened?: string[]; limit?: number; on?: string }) {
    const result = settings(next);
    for (const id of next.opened ?? opened) {
      result.append("open", id);
    }
    setParams(result);
  }
  const search = settings({}).toString();
  const pathFrom = (node: GraphNode) => graphPath(node) + (search && `?${search}`);
  return { limit, opened, on, change, pathFrom };
}

function Explorer({ type, nodeKey }: { type: NodeType; nodeKey: string }) {
  const { limit, opened, on, change, pathFrom } = useView();
  const query = useQuery(neighboursQuery({ type, key: nodeKey }, limit, on));
  const unknownThen = on && query.error instanceof ApiError && query.error.status === 404;
  const nodes = opened.flatMap((id) => {
    const node = parseId(id);
    return node ? [{ id, ...node }] : [];
  });
  const steps = useQueries({
    queries: nodes.map((node) => neighboursQuery(node, limit, on)),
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
      <DayPicker key={on} on={on} onChange={(day) => change({ on: day })} />
      <div className="mt-4">
        {unknownThen ? (
          <p className="max-w-3xl">
            At the end of {formatDate(on)}, SENTINEL did not know {nodeKey}. It may have existed
            already. Choose a later day.
          </p>
        ) : (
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
                  <p
                    role="alert"
                    className="mt-4 rounded-xl border border-critical/50 bg-panel p-4"
                  >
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
                  pathFrom={pathFrom}
                />
              </>
            )}
          </QueryState>
        )}
      </div>
    </>
  );
}

interface DayPickerProps {
  on: string | undefined;
  onChange: (day: string | undefined) => void;
}

function DayPicker({ on, onChange }: DayPickerProps) {
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onChange(String(new FormData(event.currentTarget).get("on")));
      }}
      className="mt-4 flex flex-wrap items-end gap-3"
    >
      <label className="grid gap-1">
        <span className="text-sm text-muted">As known at the end of (UTC)</span>
        <input
          type="date"
          name="on"
          required
          defaultValue={on}
          min="2000-01-01"
          max={new Date().toISOString().slice(0, 10)}
          className="field"
        />
      </label>
      <button type="submit" className="field">
        Show that day
      </button>
      {on && (
        <button type="button" onClick={() => onChange(undefined)} className="field">
          Back to now
        </button>
      )}
    </form>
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
  pathFrom: Exploration["pathFrom"];
}

function View({ start, found, opened, setOpened, pathFrom }: ViewProps) {
  const [selectedId, setSelectedId] = useState<string>();
  // The map is new at each render, but its contents are not.
  // biome-ignore lint/correctness/useExhaustiveDependencies: compared by contents
  const graph = useMemo(() => buildGraph(start, found), [start, ...pad([...found.values()])]);
  const selected = graph.edges.find(({ id }) => id === selectedId);

  const exploration: Exploration = {
    pathFrom,
    isPresent: start.known_at === null,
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

  const day = start.known_at && (
    <p className="mt-3 max-w-3xl font-medium">
      This is what SENTINEL knew at the end of {formatDate(start.known_at)}. A source may have
      stated a link earlier.
    </p>
  );
  if (graph.edges.length === 0) {
    return (
      <>
        {day}
        <p className="mt-6 max-w-3xl">
          {day
            ? "It had not collected any link for this by then. Choose a later day."
            : "No source that SENTINEL collects links this to a vendor, product or technique. That does not mean that no link exists."}
        </p>
      </>
    );
  }
  const attack = [...graph.nodes.values()].some(
    ({ node }) => !["vulnerability", "vendor", "product"].includes(node.type),
  );
  return (
    <>
      {day}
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
      {attack && <NewestAttackNotice knownAt={start.known_at} />}
    </>
  );
}

/** A list of dependencies must keep its length. */
const pad = (items: GraphNeighbours[]) =>
  Array.from({ length: MOST_OPEN }, (_, index) => items[index]);
