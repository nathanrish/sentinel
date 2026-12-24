import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { api, type Severity, type VulnerabilityPage } from "../api/client";
import { PageButtons } from "../components/PageButtons";
import { QueryState } from "../components/QueryState";
import { Score } from "../components/Score";
import { SearchField } from "../components/SearchField";
import { SourceNotice } from "../components/SourceNotice";
import { formatCount, formatDate, formatProbability, UNKNOWN } from "../format";

const PAGE_SIZE = 25;
const SEVERITIES: Severity[] = ["critical", "high", "medium", "low"];
const CWE = /^CWE-\d{1,5}$/;
const FIELD = "field";

/** Filters live in the address, so a view can be shared and restored. */
function useFilters() {
  const [params, setParams] = useSearchParams();
  const requestedPage = Number(params.get("page"));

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

  const severity = SEVERITIES.find((value) => value === params.get("severity"));
  const cwe = params.get("cwe") ?? "";
  return {
    all: params.get("scope") === "all",
    severity,
    cwe: CWE.test(cwe) ? cwe : "",
    search: params.get("search") ?? "",
    ransomware: params.get("ransomware") === "known",
    removed: params.get("removed") === "include",
    from: params.get("from") ?? "",
    to: params.get("to") ?? "",
    page: Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1,
    change,
    // The dates and the KEV filters mean different things in the two lists, so they do not carry over.
    showAll: (all: boolean) =>
      setParams((current) => {
        const next = new URLSearchParams(all ? { scope: "all" } : {});
        for (const name of ["search", "severity", "cwe"]) {
          const value = current.get(name);
          if (value) {
            next.set(name, value);
          }
        }
        return next;
      }),
    clear: () => setParams(params.get("scope") === "all" ? { scope: "all" } : {}),
  };
}

type Filters = ReturnType<typeof useFilters>;

export function VulnerabilitiesPage() {
  const filters = useFilters();
  const request = {
    search: filters.search || undefined,
    severity: filters.severity,
    cwe: filters.cwe || undefined,
    ...(filters.all
      ? {
          scope: "all" as const,
          published_from: filters.from || undefined,
          published_to: filters.to || undefined,
        }
      : {
          ransomware_only: filters.ransomware || undefined,
          include_removed: filters.removed || undefined,
          added_from: filters.from || undefined,
          added_to: filters.to || undefined,
        }),
    limit: PAGE_SIZE,
    offset: (filters.page - 1) * PAGE_SIZE,
  };
  const query = useQuery({
    queryKey: ["vulnerabilities", request],
    queryFn: ({ signal }) => api.vulnerabilities(request, signal),
    placeholderData: keepPreviousData,
  });

  return (
    <>
      <SourceNotice />
      <h1 className="text-3xl font-semibold">Vulnerabilities</h1>
      <p className="mt-2 max-w-2xl text-muted">
        {filters.all
          ? "Every record of the CVE List. A score says how severe a flaw could be, not whether anyone uses it."
          : "Vulnerabilities that CISA lists as exploited in real attacks. A vulnerability that is not listed may still be exploited."}
      </p>
      <FilterBar filters={filters} />
      <QueryState query={query} loadingLabel="Loading vulnerabilities…">
        {(page) =>
          page.items.length > 0 ? (
            <Results page={page} filters={filters} />
          ) : (
            <div className="rounded-xl border border-line p-8">
              <p className="font-semibold">No vulnerabilities match</p>
              <button
                type="button"
                onClick={filters.clear}
                className="mt-3 cursor-pointer text-link-underlined"
              >
                Clear filters
              </button>
            </div>
          )
        }
      </QueryState>
    </>
  );
}

function FilterBar({ filters }: { filters: Filters }) {
  const { change } = filters;
  return (
    <search className="my-6 flex flex-wrap items-end gap-4">
      <label className="grid gap-1">
        <span className="text-sm text-muted">Show</span>
        <select
          value={filters.all ? "all" : "exploited"}
          onChange={(event) => filters.showAll(event.target.value === "all")}
          className={FIELD}
        >
          <option value="exploited">Known exploited</option>
          <option value="all">All CVEs</option>
        </select>
      </label>
      <SearchField
        value={filters.search}
        placeholder="CVE ID, vendor, product or name"
        onSearch={(value) => change("search", value)}
      />
      <label className="grid gap-1">
        <span className="text-sm text-muted">Severity</span>
        <select
          value={filters.severity ?? ""}
          onChange={(event) => change("severity", event.target.value)}
          className={`${FIELD} capitalize`}
        >
          <option value="">Any</option>
          {SEVERITIES.map((severity) => (
            <option key={severity} value={severity}>
              {severity}
            </option>
          ))}
        </select>
      </label>
      <CweField key={filters.cwe} filters={filters} />
      <label className="grid gap-1">
        <span className="text-sm text-muted">{filters.all ? "Published" : "Added"} from</span>
        <input
          type="date"
          value={filters.from}
          onChange={(event) => change("from", event.target.value)}
          className={FIELD}
        />
      </label>
      <label className="grid gap-1">
        <span className="text-sm text-muted">{filters.all ? "Published" : "Added"} to</span>
        <input
          type="date"
          value={filters.to}
          onChange={(event) => change("to", event.target.value)}
          className={FIELD}
        />
      </label>
      {!filters.all && (
        <>
          <label className="flex items-center gap-2 py-2">
            <input
              type="checkbox"
              checked={filters.ransomware}
              onChange={(event) => change("ransomware", event.target.checked ? "known" : "")}
            />
            Known ransomware use
          </label>
          <label className="flex items-center gap-2 py-2">
            <input
              type="checkbox"
              checked={filters.removed}
              onChange={(event) => change("removed", event.target.checked ? "include" : "")}
            />
            Include removed
          </label>
        </>
      )}
    </search>
  );
}

/** Applied on Enter or when the field loses focus, because half an ID matches nothing. */
function CweField({ filters }: { filters: Filters }) {
  function apply(value: string) {
    const digits = value.trim().replace(/^CWE-?/i, "");
    const cwe = `CWE-${digits}`;
    if (digits === "" || CWE.test(cwe)) {
      const next = digits && cwe;
      if (next !== filters.cwe) {
        filters.change("cwe", next);
      }
    }
  }
  return (
    <label className="grid gap-1">
      <span className="text-sm text-muted">Weakness</span>
      <input
        type="text"
        defaultValue={filters.cwe}
        placeholder="CWE-79"
        maxLength={9}
        size={9}
        onBlur={(event) => apply(event.target.value)}
        onKeyDown={(event) => event.key === "Enter" && apply(event.currentTarget.value)}
        className={FIELD}
      />
    </label>
  );
}

function Results({ page, filters }: { page: VulnerabilityPage; filters: Filters }) {
  const first = page.offset + 1;
  const last = page.offset + page.items.length;
  const headings = [
    "CVE",
    "Name",
    "Vendor and product",
    "CVSS",
    "EPSS",
    ...(filters.all ? ["Published", "In KEV"] : ["Added", "Ransomware use"]),
  ];
  return (
    <>
      <p aria-live="polite" className="mb-3 text-sm text-muted">
        {formatCount(first)} to {formatCount(last)} of {formatCount(page.total)}, newest first
      </p>
      <div className="panel overflow-x-auto">
        <table className="w-full min-w-3xl text-left">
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
            {page.items.map(
              ({ cve_id, name, kev, products, score, epss, published_at, rejected }) => (
                <tr key={cve_id} className="border-t border-line align-top hover:bg-raised/40">
                  <th scope="row" className="whitespace-nowrap px-4 py-3 font-medium">
                    <Link
                      to={`/vulnerabilities/${cve_id}`}
                      className="text-link tabular-nums underline-offset-4 hover:underline"
                    >
                      {cve_id}
                    </Link>
                    {kev && !kev.listed && (
                      <span className="block text-sm text-warning">Removed from KEV</span>
                    )}
                    {rejected && <span className="block text-sm text-warning">Rejected</span>}
                  </th>
                  <td className="px-4 py-3">{name}</td>
                  <td className="px-4 py-3">
                    {kev ? (
                      <>
                        {kev.vendor}
                        <span className="block text-sm text-muted">{kev.product}</span>
                      </>
                    ) : (
                      <span className="line-clamp-2">{products || UNKNOWN}</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <Score score={score} />
                  </td>
                  <td className="px-4 py-3 tabular-nums">
                    {epss ? (
                      <>
                        {formatProbability(epss.score)}
                        <span className="mt-1.5 block h-1 w-20 rounded-full bg-raised">
                          <span
                            className="block h-full min-w-0.5 rounded-full bg-forecast"
                            style={{ width: `${epss.score * 100}%` }}
                          />
                        </span>
                      </>
                    ) : (
                      <span className="text-muted">Not scored</span>
                    )}
                  </td>
                  {filters.all ? (
                    <>
                      <td className="whitespace-nowrap px-4 py-3">{formatDate(published_at)}</td>
                      <td className="px-4 py-3">{kev?.listed ? "Yes" : "Not listed"}</td>
                    </>
                  ) : (
                    <>
                      <td className="whitespace-nowrap px-4 py-3">{formatDate(kev?.date_added)}</td>
                      <td className="px-4 py-3">
                        {kev?.ransomware_use === "known" ? (
                          <span className="font-medium text-exploited">Known</span>
                        ) : (
                          <span className="text-muted">{UNKNOWN}</span>
                        )}
                      </td>
                    </>
                  )}
                </tr>
              ),
            )}
          </tbody>
        </table>
      </div>
      <PageButtons
        page={filters.page}
        hasMore={last < page.total}
        onChange={(next) => filters.change("page", next > 1 ? String(next) : "")}
        labels={["Newer", "Older"]}
      />
    </>
  );
}
