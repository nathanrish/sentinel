import { TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import type { Experiment } from "../api/client";
import { formatDate, formatQuantity } from "../format";
import { resultOf, verdictOf } from "./experiment";

export function Verdict({ experiment }: { experiment: Experiment }) {
  const { label, icon: Icon, colour } = verdictOf(resultOf(experiment));
  return (
    <p className={`flex items-center gap-2 ${colour}`}>
      <Icon aria-hidden="true" className="size-4.5 shrink-0" />
      {label}
    </p>
  );
}

/** What weakens the result, whatever the verdict says. */
export function Doubts({ experiment }: { experiment: Experiment }) {
  const { author, foreknowledge, runs } = experiment;
  const repetitions = runs.filter(({ number }) => number > 1);
  const disagreeing = repetitions.filter(({ reproduced }) => reproduced === false).length;
  return (
    <>
      {foreknowledge && (
        <Doubt>
          The author may have known some of the outcomes
          {author.knows_until && `, with knowledge until ${formatDate(author.knows_until)}`}. A good
          score proves little.
        </Doubt>
      )}
      {disagreeing > 0 && (
        <Doubt>
          {formatQuantity(disagreeing, "repetition")} of {repetitions.length} came to another
          result.
        </Doubt>
      )}
    </>
  );
}

function Doubt({ children }: { children: ReactNode }) {
  return (
    <p className="flex max-w-prose items-start gap-2">
      <TriangleAlert aria-hidden="true" className="mt-1 size-4.5 shrink-0 text-warning" />
      <span>{children}</span>
    </p>
  );
}

export const describeAuthor = ({ author }: Experiment) =>
  author.kind === "agent" ? `${author.name}, an AI agent` : author.name;
