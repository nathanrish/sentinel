import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useEffectEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api, type VulnerabilityPage } from "../api/client";
import { QueryState } from "../components/QueryState";
import { SourceNotice } from "../components/SourceNotice";
import { formatCount, formatDate, UNKNOWN } from "../format";

const PAGE_SIZE = 25;
const SEARCH_DELAY_MS = 300;
const FIELD = "rounded-md border border-line bg-panel px-3 py-2";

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

  return {
    search: params.get("search") ?? "",
    ransomware: params.get("ransomware") === "known",
    removed: params.get("removed") === "include",
    from: params.get("from") ?? "",
    to: params.get("to") ?? "",
    page: Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1,
    change,
    clear: () => setParams({}),
  };
}

type Filters = ReturnType<typeof useFilters>;

export function VulnerabilitiesPage() {
  const filters = useFilters();
  const request = {
    search: filters.search || undefined,
    ransomware_only: filters.ransomware || undefined,
    include_removed: filters.removed || undefined,
    added_from: filters.from || undefined,
    added_to: filters.to || undefined,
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
      <h1 className="text-2xl font-semibold">Exploited vulnerabilities</h1>
      <p className="mt-2 max-w-2xl text-muted">
        Vulnerabilities that CISA lists as exploited in real attacks. A vulnerability that is not
        listed may still be exploited.
      </p>
      <FilterBar filters={filters} />
      <QueryState query={query} loadingLabel="Loading vulnerabilities…">
        {(page) =>
          page.items.length > 0 ? (
            <Results page={page} filters={filters} />
          ) : (
            <div className="rounded-lg border border-line p-8">
              <p className="font-semibold">No vulnerabilities match</p>
              <button
                type="button"
                onClick={filters.clear}
                className="mt-3 cursor-pointer text-link underline underline-offset-4"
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
  const [text, setText] = useState(filters.search);
  const { search, change } = filters;

  // Follow the address when it changes from elsewhere, such as the back button or "Clear filters".
  useEffect(() => setText(search), [search]);

  // Reads the address when the delay ends, so a filter changed meanwhile is not lost.
  const applySearch = useEffectEvent((value: string) => {
    if (value !== search) {
      change("search", value);
    }
  });
  useEffect(() => {
    const timer = setTimeout(() => applySearch(text.trim()), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [text]);

  return (
    <search className="my-6 flex flex-wrap items-end gap-4">
      <label className="grid grow basis-64 gap-1">
        <span className="text-sm text-muted">Search</span>
        <input
          type="search"
          value={text}
          maxLength={100}
          onChange={(event) => setText(event.target.value)}
          placeholder="CVE ID, vendor, product or name"
          className={FIELD}
        />
      </label>
      <label className="grid gap-1">
        <span className="text-sm text-muted">Added from</span>
        <input
          type="date"
          value={filters.from}
          onChange={(event) => change("from", event.target.value)}
          className={FIELD}
        />
      </label>
      <label className="grid gap-1">
        <span className="text-sm text-muted">Added to</span>
        <input
          type="date"
          value={filters.to}
          onChange={(event) => change("to", event.target.value)}
          className={FIELD}
        />
      </label>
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
    </search>
  );
}

function Results({ page, filters }: { page: VulnerabilityPage; filters: Filters }) {
  const first = page.offset + 1;
  const last = page.offset + page.items.length;
  return (
    <>
      <p aria-live="polite" className="mb-3 text-sm text-muted">
        {formatCount(first)} to {formatCount(last)} of {formatCount(page.total)}, newest first
      </p>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="w-full min-w-3xl text-left">
          <thead className="bg-panel text-sm text-muted">
            <tr>
              {["CVE", "Name", "Vendor and product", "Added", "Ransomware use"].map((heading) => (
                <th key={heading} scope="col" className="px-4 py-3 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {page.items.map(({ cve_id, name, kev }) => (
              <tr key={cve_id} className="border-t border-line align-top">
                <th scope="row" className="whitespace-nowrap px-4 py-3 font-medium">
                  <Link
                    to={`/vulnerabilities/${cve_id}`}
                    className="text-link tabular-nums underline-offset-4 hover:underline"
                  >
                    {cve_id}
                  </Link>
                  {!kev.listed && <span className="block text-sm text-warning">Removed</span>}
                </th>
                <td className="px-4 py-3">{name}</td>
                <td className="px-4 py-3">
                  {kev.vendor}
                  <span className="block text-sm text-muted">{kev.product}</span>
                </td>
                <td className="whitespace-nowrap px-4 py-3">{formatDate(kev.date_added)}</td>
                <td className="px-4 py-3">
                  {kev.ransomware_use === "known" ? (
                    <span className="font-medium text-critical">Known</span>
                  ) : (
                    <span className="text-muted">{UNKNOWN}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <nav aria-label="Pages" className="mt-4 flex justify-between">
        <PageButton
          label="Newer"
          disabled={filters.page <= 1}
          onClick={() => filters.change("page", filters.page > 2 ? String(filters.page - 1) : "")}
        />
        <PageButton
          label="Older"
          disabled={last >= page.total}
          onClick={() => filters.change("page", String(filters.page + 1))}
        />
      </nav>
    </>
  );
}

function PageButton(props: { label: string; disabled: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      disabled={props.disabled}
      onClick={props.onClick}
      className="cursor-pointer rounded-md border border-line px-4 py-2 hover:border-muted disabled:cursor-default disabled:opacity-40"
    >
      {props.label}
    </button>
  );
}
