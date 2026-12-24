import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router";
import { api, type Overview, type SourceStatus } from "../api/client";
import { MatrixLegend, MatrixOverview, matrixTable } from "../components/charts/TechniqueMatrix";
import { ChartPanel, Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { SourceNotice } from "../components/SourceNotice";
import { formatCount, formatQuantity, formatTime } from "../format";
import { FRESHNESS } from "../freshness";
import { filterExploited, type OverviewFilters, PERIODS, type Period } from "../overview/data";
import {
  Additions,
  Latest,
  Rises,
  Signals,
  Vendors,
  Weaknesses,
} from "../overview/ExploitedPanels";
import { Figures, SeverityBar } from "../overview/Figures";
import { Landscape } from "../overview/Landscape";

/** Filters live in the address, so a view can be shared and restored. */
function useOverviewFilters() {
  const [params, setParams] = useSearchParams();
  const period = params.get("period") ?? "";
  const filters: OverviewFilters = {
    period: period in PERIODS ? (period as Period) : "12m",
    ransomwareOnly: params.get("ransomware") === "known",
    vendor: params.get("vendor"),
  };
  function change(name: string, value: string | null) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (value) {
        next.set(name, value);
      } else {
        next.delete(name);
      }
      return next;
    });
  }
  return { filters, change };
}

type Change = ReturnType<typeof useOverviewFilters>["change"];

export function OverviewPage() {
  const query = useQuery({
    queryKey: ["overview"],
    queryFn: ({ signal }) => api.overview(signal),
  });
  return (
    <>
      <SourceNotice />
      <h1 className="text-3xl font-semibold">Command center</h1>
      <QueryState query={query} loadingLabel="Loading the overview…">
        {(overview) => <Dashboard overview={overview} />}
      </QueryState>
    </>
  );
}

function Dashboard({ overview }: { overview: Overview }) {
  const { filters, change } = useOverviewFilters();
  const { period, ransomwareOnly, vendor } = filters;
  const items = useMemo(
    () => filterExploited(overview, { period, ransomwareOnly, vendor }),
    [overview, period, ransomwareOnly, vendor],
  );
  const forecast = useQuery({
    queryKey: ["forecast"],
    queryFn: ({ signal }) => api.forecast(signal),
  });
  const shared = { overview, filters, items };
  return (
    <>
      <p className="mt-1 mb-7 text-muted">
        What is being disclosed, what is being exploited, and what to expect. As of{" "}
        {formatTime(overview.built_at)}.
      </p>
      <Figures overview={overview} forecast={forecast.data} />
      <div className="mt-9">
        <Landscape overview={overview} />
      </div>
      <SeverityBar overview={overview} />

      <h2 className="mt-14 text-2xl font-semibold">Exploited vulnerabilities</h2>
      <FilterRow overview={overview} filters={filters} shown={items.length} change={change} />
      <div className="grid gap-4 xl:grid-cols-12">
        <Additions {...shared} forecast={forecast.data?.next ?? null} />
        <Latest items={items} />
        <Vendors {...shared} onSelect={(name) => change("vendor", name)} />
        <Signals {...shared} />
        <Weaknesses {...shared} />
        <Rises epss={overview.epss} />
      </div>

      <h2 className="mt-14 mb-4 text-2xl font-semibold">How attackers work</h2>
      <Matrix />

      <h2 className="mt-14 mb-4 text-2xl font-semibold">Where this comes from</h2>
      <SourceHealth />
    </>
  );
}

interface FilterRowProps {
  overview: Overview;
  filters: OverviewFilters;
  shown: number;
  change: Change;
}

function FilterRow({ overview, filters, shown, change }: FilterRowProps) {
  const { period, ransomwareOnly, vendor } = filters;
  return (
    <search className="my-4 flex flex-wrap items-center gap-x-6 gap-y-3">
      <fieldset className="flex rounded-md border border-line bg-panel p-0.5">
        <legend className="sr-only">Period</legend>
        {Object.entries(PERIODS).map(([value, { label }]) => (
          <label
            key={value}
            className="cursor-pointer rounded px-3 py-1.5 text-muted has-checked:bg-raised has-checked:text-ink has-focus-visible:outline-2 has-focus-visible:outline-link"
          >
            <input
              type="radio"
              name="period"
              className="sr-only"
              checked={period === value}
              onChange={() => change("period", value === "12m" ? null : value)}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <label className="flex cursor-pointer items-center gap-2">
        <input
          type="checkbox"
          checked={ransomwareOnly}
          onChange={(event) => change("ransomware", event.target.checked ? "known" : null)}
        />
        Known ransomware use
      </label>
      {vendor !== null && (
        <button
          type="button"
          onClick={() => change("vendor", null)}
          className="flex items-center gap-2 rounded-md border border-exploited bg-exploited/15 px-3 py-1.5"
        >
          <span className="sr-only">Remove the filter</span> {vendor}
          <X aria-hidden="true" className="size-4" />
        </button>
      )}
      <p aria-live="polite" className="text-muted">
        {formatCount(shown)} of {formatQuantity(overview.exploited.length, "exploited CVE")}
      </p>
    </search>
  );
}

function Matrix() {
  const query = useQuery({
    queryKey: ["attack-matrix", undefined],
    queryFn: ({ signal }) => api.attackMatrix(undefined, signal),
  });
  return (
    <QueryState query={query} loadingLabel="Loading ATT&CK…">
      {(matrix) => (
        <ChartPanel
          title="Techniques by the groups that use them"
          empty={!matrix.release && "ATT&CK has not been collected yet."}
          basis={`MITRE ATT&CK for Enterprise ${matrix.release?.version ?? ""}, all current techniques. The count covers groups that MITRE says use a technique or its sub-techniques. © ${new Date(matrix.release?.released_at ?? 0).getUTCFullYear()} The MITRE Corporation. This work is reproduced and distributed with the permission of The MITRE Corporation.`}
          table={matrixTable(matrix)}
        >
          <div className="mb-4 flex flex-wrap justify-between gap-3">
            <Link to="/attack" className="text-link-underlined">
              Open the matrix with names
            </Link>
            <MatrixLegend matrix={matrix} />
          </div>
          <MatrixOverview matrix={matrix} />
        </ChartPanel>
      )}
    </QueryState>
  );
}

function SourceHealth() {
  const query = useQuery({ queryKey: ["sources"], queryFn: ({ signal }) => api.sources(signal) });
  return (
    <QueryState query={query} loadingLabel="Loading sources…">
      {(sources) => (
        <Panel
          title="Sources"
          action={
            <Link to="/sources" className="text-sm text-link underline-offset-4 hover:underline">
              Collection history
            </Link>
          }
        >
          {sources.length === 0 && <p className="text-muted">No source has been collected yet.</p>}
          <ul className="grid gap-x-8 gap-y-4 sm:grid-cols-2 xl:grid-cols-4">
            {sources.map((source) => (
              <SourceState key={source.id} source={source} />
            ))}
          </ul>
        </Panel>
      )}
    </QueryState>
  );
}

function SourceState({ source }: { source: SourceStatus }) {
  const { label, icon: Icon, className } = FRESHNESS[source.freshness];
  return (
    <li>
      <p className="font-medium">{source.name}</p>
      <p className={`mt-1 flex items-center gap-2 ${className}`}>
        <Icon aria-hidden="true" className="size-4" />
        {label}
      </p>
      {source.last_success_at && (
        <p className="text-sm text-muted">{formatTime(source.last_success_at)}</p>
      )}
    </li>
  );
}
