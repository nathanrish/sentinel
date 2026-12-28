import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api, type Experiment } from "../api/client";
import { AnalystsOnly } from "../components/AnalystsOnly";
import { Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { formatTime } from "../format";
import { Comparison } from "../lab/Comparison";
import { describeGain, gainOf, metricName, resultOf } from "../lab/experiment";
import { Doubts, describeAuthor, Verdict } from "../lab/Verdict";

const COMPARE = "compare";

export function LabPage() {
  return (
    <>
      <p className="mb-2">
        <Link to="/forecast" className="text-link-underlined">
          KEV forecast
        </Link>
      </p>
      <h1 className="text-3xl font-semibold">Research lab</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        Every experiment declares its question and what counts as a failure before it runs. The lab
        judges it, and keeps it whatever the result. An accepted experiment changes no forecast: a
        person{" "}
        <Link to="/models" className="text-link-underlined">
          chooses the model
        </Link>{" "}
        that serves.
      </p>
      <AnalystsOnly
        title="Only analysts can read the experiments"
        reason="They name their authors and show unreviewed programs, so they are not public."
      >
        <Experiments />
      </AnalystsOnly>
    </>
  );
}

function Experiments() {
  const query = useQuery({
    queryKey: ["experiments"],
    queryFn: ({ signal }) => api.experiments(signal),
  });
  const [search, setSearch] = useSearchParams();
  // The address follows the selection, so that a comparison can be shared. It changes too late to
  // be the selection itself.
  const [chosen, setChosen] = useState(() => search.getAll(COMPARE));

  function select(id: string, selected: boolean) {
    const next = chosen.filter((other) => other !== id);
    if (selected) {
      next.push(id);
    }
    setChosen(next);
    setSearch({ [COMPARE]: next }, { replace: true, preventScrollReset: true });
  }

  return (
    <QueryState query={query} loadingLabel="Loading the experiments…">
      {(experiments) => {
        if (experiments.length === 0) {
          return <NoExperiments />;
        }
        const compared = experiments.filter(({ id }) => chosen.includes(id));
        return (
          <div className="grid gap-6">
            {compared.length > 1 && <Comparison experiments={compared} />}
            <Panel title="Experiments, the newest first">
              <p role="status" className="mb-3 text-muted">
                {compared.length === 0 && "Select two or more to compare them."}
                {compared.length === 1 && "Select another one to compare it with."}
                {compared.length > 1 && `${compared.length} are compared above.`}
              </p>
              <ul>
                {experiments.map((experiment) => (
                  <Row
                    key={experiment.id}
                    experiment={experiment}
                    selected={chosen.includes(experiment.id)}
                    onSelect={(selected) => select(experiment.id, selected)}
                  />
                ))}
              </ul>
            </Panel>
          </div>
        );
      }}
    </QueryState>
  );
}

interface RowProps {
  experiment: Experiment;
  selected: boolean;
  onSelect: (selected: boolean) => void;
}

function Row({ experiment, selected, onSelect }: RowProps) {
  const gain = gainOf(resultOf(experiment));
  return (
    <li className="grid gap-x-8 gap-y-3 border-t border-line py-4 first:border-t-0 lg:grid-cols-[1fr_16rem]">
      <div className="grid min-w-0 gap-1.5">
        <h3 className="text-lg font-medium break-words">
          <Link to={`/lab/${experiment.id}`} className="text-link-underlined">
            {experiment.title}
          </Link>
        </h3>
        <p className="max-w-prose break-words">{experiment.question}</p>
        <Verdict experiment={experiment} />
        <Doubts experiment={experiment} />
        <p className="text-sm break-words text-muted">
          Attempt {experiment.attempt} on these outcomes ({experiment.challenge}), by{" "}
          {describeAuthor(experiment)}, {formatTime(experiment.at)}
        </p>
      </div>
      <div className="lg:text-right">
        {gain && (
          <p>
            <span className="block text-sm text-muted">
              Gain in {metricName(experiment.metric).toLowerCase()}, with its interval
            </span>
            <span className="tabular-nums">{describeGain(gain)}</span>
          </p>
        )}
        <label className="mt-2 inline-flex cursor-pointer items-center gap-2">
          <input
            type="checkbox"
            checked={selected}
            onChange={(event) => onSelect(event.target.checked)}
            className="size-4.5 accent-volume"
          />
          <span>
            Compare <span className="sr-only">{experiment.title}</span>
          </span>
        </label>
      </div>
    </li>
  );
}

function NoExperiments() {
  return (
    <Panel title="No experiments yet">
      <p className="max-w-prose">
        Experiments are submitted on the command line of the research lab, because each one runs a
        program in a sandbox. Every one that is recorded in this database appears here, also if it
        fails.
      </p>
      <p className="mt-3">
        <a
          href="https://github.com/nathanrish/sentinel/blob/main/docs/research/lab-known-result.md"
          className="text-link-underlined"
        >
          How to submit one, with the lab's first results
        </a>
      </p>
    </Panel>
  );
}
