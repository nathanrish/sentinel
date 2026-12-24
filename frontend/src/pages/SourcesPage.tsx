import { useQuery } from "@tanstack/react-query";
import { api, type Run, type SourceStatus } from "../api/client";
import { QueryState } from "../components/QueryState";
import { formatCount, formatQuantity, formatTime } from "../format";
import { FRESHNESS } from "../freshness";

export function SourcesPage() {
  const query = useQuery({ queryKey: ["sources"], queryFn: ({ signal }) => api.sources(signal) });
  return (
    <>
      <h1 className="text-3xl font-semibold">Sources</h1>
      <p className="mt-2 text-muted">Where the data comes from and how current it is.</p>
      <div className="mt-6 grid gap-6">
        <QueryState query={query} loadingLabel="Loading sources…">
          {(sources) =>
            sources.length > 0 ? (
              sources.map((source) => <Source key={source.id} source={source} />)
            ) : (
              <p>No source has been collected yet. The worker collects each one when it starts.</p>
            )
          }
        </QueryState>
      </div>
    </>
  );
}

function Source({ source }: { source: SourceStatus }) {
  const runs = useQuery({
    queryKey: ["runs", source.id],
    queryFn: ({ signal }) => api.runs(source.id, signal),
  });
  const freshness = FRESHNESS[source.freshness];
  const Icon = freshness.icon;
  return (
    <section aria-label={source.name} className="panel p-5">
      <h2 className="text-xl font-semibold">
        <a href={source.homepage_url} rel="noreferrer" className="hover:underline">
          {source.name}
        </a>
      </h2>
      <p className="mt-2">
        <span className={`font-medium ${freshness.className}`}>
          <Icon aria-hidden="true" className="mr-1.5 inline size-5 align-text-bottom" />
          {freshness.label}.
        </span>{" "}
        {source.last_success_at &&
          `Last collected ${formatTime(source.last_success_at)}, version ${source.source_version}.`}
      </p>
      {source.last_failure && (
        <p className="mt-2 text-warning">
          Latest attempt failed: {source.last_failure.error_summary}
        </p>
      )}
      <p className="mt-2 text-sm text-muted">Data licence: {source.licence}</p>
      <h3 className="mt-6 font-semibold">Recent collections</h3>
      <QueryState query={runs} loadingLabel="Loading collections…">
        {(items) => (
          <>
            <RunMarks items={items} />
            <Runs items={items} />
          </>
        )}
      </QueryState>
    </section>
  );
}

/** The runs at a glance, oldest first. The table below holds the same runs. */
function RunMarks({ items }: { items: Run[] }) {
  const failed = items.filter(({ status }) => status === "failed").length;
  return (
    <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
      <span aria-hidden="true" className="flex gap-1">
        {items.toReversed().map((run) => (
          <span
            key={run.id}
            className={`grid h-7 w-3 place-items-center rounded-sm ${
              run.status === "succeeded"
                ? "bg-volume"
                : run.status === "failed"
                  ? "border-2 border-warning"
                  : "bg-line"
            }`}
          />
        ))}
      </span>
      <span className="text-sm text-muted">
        {failed === 0
          ? `No failure in ${formatQuantity(items.length, "collection")}`
          : `${failed} of ${formatQuantity(items.length, "collection")} failed`}
      </span>
    </div>
  );
}

function Runs({ items }: { items: Run[] }) {
  return (
    <div className="mt-2 overflow-x-auto">
      <table className="w-full min-w-2xl text-left">
        <thead className="text-sm text-muted">
          <tr>
            {["Started", "Result", "Added", "Changed", "Removed", "Rejected"].map((heading) => (
              <th key={heading} scope="col" className="py-2 pr-6 font-medium">
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {items.map((run) => (
            <tr key={run.id} className="border-t border-line">
              <td className="py-2 pr-6">{formatTime(run.started_at)}</td>
              <td
                className={`py-2 pr-6 capitalize ${run.status === "failed" ? "text-warning" : ""}`}
              >
                {run.status}
              </td>
              {[
                run.records_added,
                run.records_changed,
                run.records_removed,
                run.records_rejected,
              ].map((count, index) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: the columns never change order
                <td key={index} className="py-2 pr-6">
                  {run.status === "succeeded" ? formatCount(count) : "–"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
