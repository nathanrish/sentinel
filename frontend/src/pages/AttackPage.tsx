import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { api, type AttackPage as Page } from "../api/client";
import { attackPath, KIND_LABELS, KINDS, parseKind } from "../attack";
import { AttackNotice, ReleasePicker } from "../components/AttackRelease";
import { MatrixGrid, MatrixLegend, matrixTable } from "../components/charts/TechniqueMatrix";
import { PageButtons } from "../components/PageButtons";
import { ChartPanel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { SearchField } from "../components/SearchField";
import { SourceNotice } from "../components/SourceNotice";
import { formatCount } from "../format";

const PAGE_SIZE = 25;

export function AttackPage() {
  const [params, setParams] = useSearchParams();
  const kind = parseKind(params.get("kind")) ?? "technique";
  const version = params.get("version") ?? undefined;
  const search = params.get("search") ?? "";
  const retired = params.get("retired") === "include";
  const requestedPage = Number(params.get("page"));
  const page = Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;

  function change(name: string, value: string) {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        if (value) {
          next.set(name, value);
        } else {
          next.delete(name);
        }
        if (name !== "page") {
          next.delete("page");
        }
        return next;
      },
      { replace: name === "search" },
    );
  }

  const request = {
    version,
    kind,
    search: search || undefined,
    include_retired: retired || undefined,
    limit: PAGE_SIZE,
    offset: (page - 1) * PAGE_SIZE,
  };
  const query = useQuery({
    queryKey: ["attack", request],
    queryFn: ({ signal }) => api.attackObjects(request, signal),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <SourceNotice />
      <h1 className="text-3xl font-semibold">ATT&amp;CK</h1>
      <p className="mt-2 max-w-2xl text-muted">
        MITRE's catalogue of how attackers work: their techniques, the groups and software that use
        them, and what helps against them.
      </p>
      <search className="my-6 flex flex-wrap items-end gap-4">
        <label className="grid gap-1">
          <span className="text-sm text-muted">Show</span>
          <select
            value={kind}
            onChange={(event) => change("kind", event.target.value)}
            className="field"
          >
            {KINDS.map((value) => (
              <option key={value} value={value}>
                {KIND_LABELS[value].many}
              </option>
            ))}
          </select>
        </label>
        <SearchField
          value={search}
          placeholder="ATT&CK ID, name or alias"
          onSearch={(value) => change("search", value)}
        />
        <ReleasePicker version={version} onChange={(value) => change("version", value)} />
        <label className="flex items-center gap-2 py-2">
          <input
            type="checkbox"
            checked={retired}
            onChange={(event) => change("retired", event.target.checked ? "include" : "")}
          />
          Include retired
        </label>
      </search>
      {kind === "technique" && !search && !retired && page === 1 && <Matrix version={version} />}
      <QueryState query={query} loadingLabel="Loading ATT&CK…">
        {(data) => (
          <>
            <Results data={data} version={version} />
            {data.total > 0 && (
              <PageButtons
                page={page}
                hasMore={data.offset + data.items.length < data.total}
                onChange={(next) => change("page", next > 1 ? String(next) : "")}
              />
            )}
            {data.release && <AttackNotice release={data.release} />}
          </>
        )}
      </QueryState>
    </>
  );
}

function Matrix({ version }: { version: string | undefined }) {
  const query = useQuery({
    queryKey: ["attack-matrix", version],
    queryFn: ({ signal }) => api.attackMatrix(version, signal),
  });
  return (
    <div className="mb-8">
      <QueryState query={query} loadingLabel="Loading the matrix…">
        {(matrix) =>
          matrix.release && (
            <ChartPanel
              title="Matrix"
              basis={`MITRE ATT&CK for Enterprise ${matrix.release.version}, all current techniques under their tactics. The number is how many groups MITRE says use a technique or its sub-techniques. It counts reports, so well-studied techniques stand out.`}
              table={matrixTable(matrix)}
            >
              <div className="mb-3">
                <MatrixLegend matrix={matrix} />
              </div>
              <MatrixGrid matrix={matrix} version={version} />
            </ChartPanel>
          )
        }
      </QueryState>
    </div>
  );
}

function Results({ data, version }: { data: Page; version: string | undefined }) {
  if (data.items.length === 0) {
    return (
      <p className="rounded-xl border border-line p-8 font-semibold">
        {data.release ? "Nothing matches" : "ATT&CK has not been collected yet"}
      </p>
    );
  }
  // MITRE gives aliases and platforms to some kinds only.
  const kind = data.items[0]?.kind ?? "";
  const withAliases = ["group", "software", "campaign"].includes(kind);
  const withPlatforms = ["technique", "software"].includes(kind);
  const headings = [
    "ID",
    "Name",
    ...(withAliases ? ["Also known as"] : []),
    ...(withPlatforms ? ["Platforms"] : []),
  ];
  return (
    <>
      <p aria-live="polite" className="mb-3 text-sm text-muted">
        {formatCount(data.offset + 1)} to {formatCount(data.offset + data.items.length)} of{" "}
        {formatCount(data.total)}, by ID
      </p>
      <div className="panel overflow-x-auto">
        <table className="w-full min-w-2xl text-left">
          <thead className="bg-raised/50 text-sm text-muted">
            <tr>
              {headings.map((heading) => (
                <th key={heading} scope="col" className="px-4 py-3 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.items.map((item) => (
              <tr
                key={item.attack_id}
                className="border-t border-line align-top hover:bg-raised/40"
              >
                <th scope="row" className="whitespace-nowrap px-4 py-3 font-medium">
                  <Link
                    to={attackPath(item.kind, item.attack_id, version)}
                    className="text-link tabular-nums underline-offset-4 hover:underline"
                  >
                    {item.attack_id}
                  </Link>
                  {(item.revoked || item.deprecated) && (
                    <span className="block text-sm text-warning">
                      {item.revoked ? "Revoked" : "Deprecated"}
                    </span>
                  )}
                </th>
                <td className="px-4 py-3">{item.name}</td>
                {withAliases && (
                  <td className="px-4 py-3 text-muted">{item.aliases.join(", ") || "None"}</td>
                )}
                {withPlatforms && (
                  <td className="px-4 py-3 text-muted">
                    {item.platforms.join(", ") || "Not stated"}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
