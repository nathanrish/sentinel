import type { Severity as Level } from "../api/client";
import { SEVERITY_CLASSES } from "../colours";

/** The word for a severity, with its colour beside it. */
export function SeverityMark({ level }: { level: Level | "unscored" }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
      <span className={`h-3 w-1 rounded-full ${SEVERITY_CLASSES[level].fill}`} />
      <span className="inline-block first-letter:uppercase">
        {level === "unscored" ? "not scored" : level}
      </span>
    </span>
  );
}
