import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api, type SourceStatus } from "../api/client";
import { formatTime } from "../format";

function problemWith(source: SourceStatus): string | null {
  if (source.freshness === "never_collected") {
    return `${source.name} has never been collected successfully.`;
  }
  const since = `Showing data from ${formatTime(source.last_success_at)}.`;
  if (source.freshness === "stale") {
    return `${source.name} is out of date. ${since}`;
  }
  return source.last_failure ? `The last collection of ${source.name} failed. ${since}` : null;
}

/** Warn on data pages when a source is stale or failing. */
export function SourceNotice() {
  const { data } = useQuery({
    queryKey: ["sources"],
    queryFn: ({ signal }) => api.sources(signal),
  });
  if (!data) {
    return null;
  }
  const problems = data.length
    ? data.map(problemWith).filter((problem) => problem !== null)
    : ["No source has been collected yet."];
  if (problems.length === 0) {
    return null;
  }
  return (
    <div role="status" className="mb-6 rounded-lg border border-warning/60 bg-panel px-4 py-3">
      {problems.map((problem) => (
        <p key={problem}>
          <span className="font-semibold text-warning">Data notice:</span> {problem}
        </p>
      ))}
      <Link to="/sources" className="text-link underline underline-offset-4">
        See sources
      </Link>
    </div>
  );
}
