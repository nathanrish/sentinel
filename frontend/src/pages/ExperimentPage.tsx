import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router";
import { api, type ExperimentDetail, type ExperimentRun } from "../api/client";
import { AnalystsOnly } from "../components/AnalystsOnly";
import { Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { formatShare, formatTime } from "../format";
import { describeGain, formatScore, gainOf, metricName, verdictOf } from "../lab/experiment";
import { Doubts, describeAuthor, Verdict } from "../lab/Verdict";

export function ExperimentPage() {
  const { experimentId = "" } = useParams();
  return (
    <>
      <p className="mb-2">
        <Link to="/lab" className="text-link-underlined">
          All experiments
        </Link>
      </p>
      <h1 className="mb-6 text-3xl font-semibold">Experiment</h1>
      <AnalystsOnly
        title="Only analysts can read the experiments"
        reason="They name their authors and show unreviewed programs, so they are not public."
      >
        <Details key={experimentId} id={experimentId} />
      </AnalystsOnly>
    </>
  );
}

function Details({ id }: { id: string }) {
  const query = useQuery({
    queryKey: ["experiment", id],
    queryFn: ({ signal }) => api.experiment(id, signal),
  });
  return (
    <QueryState query={query} loadingLabel="Loading the experiment…">
      {(experiment) => (
        <div className="grid gap-6">
          <section aria-label="Result" className="panel grid gap-2 p-6">
            <h2 className="text-xl font-semibold break-words">{experiment.title}</h2>
            <p className="max-w-prose break-words">{experiment.question}</p>
            <Verdict experiment={experiment} />
            <Doubts experiment={experiment} />
            <p className="text-sm break-words text-muted">
              By {describeAuthor(experiment)}, {formatTime(experiment.at)}
            </p>
          </section>
          <div className="grid items-start gap-6 xl:grid-cols-2">
            <Declaration experiment={experiment} />
            <Runs runs={experiment.runs} />
          </div>
          <Panel title="The program">
            <p className="mb-3 max-w-prose text-muted">
              Programs run in a sandbox without network, and never see the outcomes of the test.
            </p>
            {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrolling region has to be reachable by keyboard */}
            <section tabIndex={0} aria-label="Source code" className="max-h-128 overflow-auto">
              <pre className="font-mono text-sm">{experiment.program}</pre>
            </section>
          </Panel>
        </div>
      )}
    </QueryState>
  );
}

function Declaration({ experiment }: { experiment: ExperimentDetail }) {
  const { baseline, failure_criterion, tolerance, seed } = experiment.protocol;
  const facts = [
    ["Data", experiment.challenge],
    ["Metric", `${metricName(experiment.metric)}, the lower the better`],
    [
      "Baseline",
      baseline.kind === "input"
        ? `The input ${baseline.name}`
        : "How often the outcome followed in the training data",
    ],
    ["Smallest gain that counts", String(failure_criterion.minimum_gain)],
    [
      "Confidence",
      `${formatShare(failure_criterion.confidence)}, shared by all attempts on these outcomes. This is attempt ${experiment.attempt}.`,
    ],
    ["A repetition may differ by", String(tolerance)],
    ["Random seed", String(seed)],
  ];
  return (
    <Panel title="Declared before the first run">
      <dl className="grid gap-3">
        {facts.map(([term, value]) => (
          <div key={term}>
            <dt className="text-sm text-muted">{term}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

function Runs({ runs }: { runs: ExperimentRun[] }) {
  return (
    <Panel title="Runs">
      {runs.length === 0 ? (
        <p className="max-w-prose text-muted">
          No run has ended. The experiment is still running, or it was interrupted.
        </p>
      ) : (
        <ol className="grid gap-5">
          {runs.map((run) => (
            <Run key={run.number} run={run} />
          ))}
        </ol>
      )}
    </Panel>
  );
}

function Run({ run }: { run: ExperimentRun }) {
  const gain = gainOf(run);
  return (
    <li className="border-l-2 border-line pl-4">
      <h3 className="font-medium">
        {run.number === 1 ? "The result" : `Repetition ${run.number - 1}`}
      </h3>
      <p>
        {verdictOf(run).label}
        {run.reproduced === true && ". It agrees with the result."}
        {run.reproduced === false && ". It does not agree with the result."}
      </p>
      <p className="mt-1 text-sm break-words whitespace-pre-line text-muted">{run.reason}</p>
      {gain && (
        <p className="mt-1 tabular-nums">
          Score {formatScore(run.metrics.candidate)}, baseline {formatScore(run.metrics.baseline)},
          gain {describeGain(gain)}
        </p>
      )}
      <p className="mt-1 text-sm text-muted">{formatTime(run.at)}</p>
    </li>
  );
}
