import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { type AttackKind, api, type GraphNode } from "../api/client";
import { QueryState } from "../components/QueryState";
import { SearchField } from "../components/SearchField";
import { SourceNotice } from "../components/SourceNotice";
import { graphPath, labelOf, NODE_TYPES } from "../graph/model";
import { NODE_STYLES } from "../graph/styles";

const SHOWN = 6;
const ATTACK_KINDS = ["group", "software", "technique"] as const satisfies AttackKind[];

async function findNodes(search: string, signal: AbortSignal): Promise<GraphNode[]> {
  const [vendors, cves, ...attack] = await Promise.all([
    api.vendors(search, SHOWN, signal),
    api.vulnerabilities({ scope: "exploited", search, limit: SHOWN, offset: 0 }, signal),
    ...ATTACK_KINDS.map((kind) =>
      api.attackObjects({ kind, search, limit: SHOWN, offset: 0 }, signal),
    ),
  ]);
  return [
    ...vendors.items.map(({ id, name }) => ({ type: "vendor" as const, key: String(id), name })),
    ...attack.flatMap(({ items }, index) =>
      items.map(({ attack_id, name }) => ({
        type: ATTACK_KINDS[index] as GraphNode["type"],
        key: attack_id,
        name,
      })),
    ),
    ...cves.items.map(({ cve_id, name }) => ({
      type: "vulnerability" as const,
      key: cve_id,
      name,
    })),
  ];
}

async function newestExploited(signal: AbortSignal): Promise<GraphNode[]> {
  const { items } = await api.vulnerabilities(
    { scope: "exploited", limit: SHOWN, offset: 0 },
    signal,
  );
  return items.map(({ cve_id, name }) => ({ type: "vulnerability", key: cve_id, name }));
}

/** Where to start in the graph. */
export function GraphStartPage() {
  const [params, setParams] = useSearchParams();
  const search = params.get("search") ?? "";
  const query = useQuery({
    queryKey: ["graph-start", search],
    queryFn: ({ signal }) => (search ? findNodes(search, signal) : newestExploited(signal)),
    placeholderData: keepPreviousData,
  });
  return (
    <>
      <SourceNotice />
      <h1 className="text-3xl font-semibold">Graph</h1>
      <p className="mt-2 max-w-3xl text-muted">
        Go step by step from a CVE, vendor or attack group to what sources link to it: the products
        it affects, the techniques it is used with, and who uses those.
      </p>
      <div className="mt-6 max-w-2xl">
        <SearchField
          value={search}
          placeholder="Vendor, exploited CVE, group, software or technique"
          onSearch={(value) => setParams(value ? { search: value } : {}, { replace: true })}
        />
      </div>
      <h2 className="mt-8 text-xl font-semibold">
        {search
          ? `Start from a match for “${search}”`
          : "Start from a CVE newly known as exploited"}
      </h2>
      <QueryState query={query} loadingLabel="Loading…">
        {(nodes) =>
          nodes.length > 0 ? (
            <ul className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {nodes.map((node) => (
                <li key={graphPath(node)} className="min-w-0">
                  <Start node={node} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4">Nothing in the graph matches.</p>
          )
        }
      </QueryState>
    </>
  );
}

function Start({ node }: { node: GraphNode }) {
  const { icon: Icon, ink } = NODE_STYLES[node.type];
  const label = labelOf(node);
  return (
    <Link
      to={graphPath(node)}
      className="flex h-full items-start gap-3 rounded-xl border border-line bg-panel p-4 hover:border-volume"
    >
      <Icon aria-hidden="true" className={`mt-0.5 size-5 shrink-0 ${ink}`} />
      <span className="min-w-0">
        <span className="block break-words font-medium">{label}</span>
        <span className="block break-words text-sm text-muted">
          {label === node.name ? NODE_TYPES[node.type].one : node.name}
        </span>
      </span>
    </Link>
  );
}
