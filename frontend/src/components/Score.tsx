import type { MainScore } from "../api/client";
import { SEVERITY_CLASSES } from "../colours";

/** A CVSS score with its provider, because providers often disagree. */
export function Score({ score }: { score: MainScore | null }) {
  if (!score) {
    return <span className="text-muted">Not scored</span>;
  }
  return (
    <>
      <span className="whitespace-nowrap tabular-nums">
        <span
          className={`mr-2 inline-block h-3 w-1 rounded-full ${SEVERITY_CLASSES[score.severity].fill}`}
        />
        {score.score.toFixed(1)} <span className="capitalize">{score.severity}</span>
      </span>
      <span className="block text-sm text-muted">
        CVSS {score.version} by {score.provider}
      </span>
    </>
  );
}
