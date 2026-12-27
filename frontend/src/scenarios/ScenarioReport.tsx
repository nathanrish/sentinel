import { FlaskConical, TriangleAlert } from "lucide-react";
import type { DefencePlan, Scenario, ScenarioResult } from "../api/client";
import { Assumptions } from "./Assumptions";
import { EffectMap } from "./EffectMap";
import { describeLimit, formatAmount, holds, measureName } from "./model";
import { PlanBars } from "./PlanBars";

interface Props {
  scenario: Scenario;
  result: ScenarioResult;
  /** Set if the numbers describe nobody. */
  madeUp?: boolean;
}

/** A scenario with its result. It always says that it is not a forecast. */
export function ScenarioReport({ scenario, result, madeUp = false }: Props) {
  return (
    <div className="grid gap-6">
      <section aria-label="Result" className="panel p-5 lg:p-7">
        <p className="flex items-start gap-3 rounded-lg border border-scenario/60 bg-scenario/10 px-4 py-3">
          <FlaskConical aria-hidden="true" className="mt-0.5 size-5 shrink-0" />
          <span>
            <strong>This is a scenario, not a forecast.</strong> It compares measures under stated
            assumptions and does not say what will happen.
            {madeUp && " Its numbers are made up and describe no real organisation."}
          </span>
        </p>
        <h2 className="mt-6 text-lg font-semibold">{scenario.title}</h2>
        <p className="mt-1 max-w-prose text-muted">{scenario.question}</p>
        {result.best ? (
          <BestPlan scenario={scenario} result={result} best={result.best} />
        ) : (
          <Conflict scenario={scenario} result={result} />
        )}
      </section>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <EffectMap scenario={scenario} plan={result.best} />
        <PlanBars scenario={scenario} result={result} />
      </div>
      <Assumptions scenario={scenario} result={result} />
    </div>
  );
}

function BestPlan({ scenario, result, best }: Props & { best: DefencePlan }) {
  const { without_measures, shifts } = result;
  const { budget } = scenario.limits;
  const kept = shifts.filter(holds).length;
  return (
    <div className="mt-6 grid gap-x-12 gap-y-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div>
        <h3 className="text-sm text-muted">Best plan within the limits</h3>
        <p className="figure mt-1 text-2xl text-balance lg:text-3xl">
          {best.measures.map((id) => measureName(scenario, id)).join(" + ") || "Take no measure"}
        </p>
        <p className="mt-3 max-w-prose">
          {kept === shifts.length
            ? `It stays the best in all ${shifts.length} changes of an assumption that are tested below.`
            : `It leaves the least loss in ${kept} of the ${shifts.length} changes of an assumption that are tested below.`}
        </p>
      </div>
      <dl className="grid content-start gap-5">
        <div>
          <dt className="text-sm text-muted">Expected loss, {scenario.loss_unit}</dt>
          <dd className="figure mt-0.5 text-2xl">
            <span className="text-muted">{formatAmount(without_measures.loss)}</span>{" "}
            <span className="text-base font-normal text-muted">falls to</span>{" "}
            {formatAmount(best.loss)}
          </dd>
        </div>
        <div>
          <dt className="text-sm text-muted">Cost, {scenario.cost_unit}</dt>
          <dd className="figure mt-0.5 text-2xl">
            {formatAmount(best.cost)}
            {typeof budget === "number" && (
              <span className="text-base font-normal text-muted">
                {" "}
                of a budget of {formatAmount(budget)}
              </span>
            )}
          </dd>
        </div>
      </dl>
    </div>
  );
}

function Conflict({ scenario, result }: Props) {
  return (
    <div className="mt-6">
      <h3 className="flex items-center gap-2 text-xl font-semibold">
        <TriangleAlert aria-hidden="true" className="size-5 text-warning" />
        No combination of measures meets every limit
      </h3>
      <p className="mt-2 text-muted">These limits clash. Changing one of them could resolve it:</p>
      <ul className="mt-2 grid list-disc gap-1 pl-5">
        {result.conflict.map((limit) => (
          <li key={`${limit.kind} ${limit.about.join()}`}>{describeLimit(scenario, limit)}</li>
        ))}
      </ul>
    </div>
  );
}
