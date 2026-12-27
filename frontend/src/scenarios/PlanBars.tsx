import type { DefencePlan, Scenario, ScenarioResult } from "../api/client";
import { ChartPanel } from "../components/Panel";
import { formatAmount, planName } from "./model";

/** The loss that is left by the plan, by each measure alone, and without any. */
export function PlanBars({ scenario, result }: { scenario: Scenario; result: ScenarioResult }) {
  const { without_measures, alone, best } = result;
  const isBest = ({ measures }: DefencePlan) => measures.join() === best?.measures.join();
  const plans = [without_measures, ...alone.filter((plan) => !isBest(plan))]
    .concat(best && best.measures.length > 0 ? [best] : [])
    .sort((a, b) => b.loss - a.loss);
  const highest = Math.max(...plans.map(({ loss }) => loss));
  const { budget } = scenario.limits;
  return (
    <ChartPanel
      title="Loss that is left"
      basis={`Expected loss in ${scenario.loss_unit}, with every assumption at its likely value. Single measures are shown whether or not they meet the limits.`}
      table={{
        headings: ["Measures", "Cost", "Loss left"],
        rows: plans.map((plan) => [
          planName(scenario, plan),
          formatAmount(plan.cost),
          formatAmount(plan.loss),
        ]),
      }}
    >
      <ul className="grid gap-4">
        {plans.map((plan) => (
          <li key={plan.measures.join()} data-testid="plan">
            <div className="flex items-baseline justify-between gap-4">
              <span className={isBest(plan) ? "font-medium" : "text-muted"}>
                {planName(scenario, plan)}
              </span>
              <span className="tabular-nums">{formatAmount(plan.loss)}</span>
            </div>
            <div className="mt-1.5 h-3.5 rounded-sm bg-raised/60">
              <div
                className={`h-full rounded-r-sm ${isBest(plan) ? "bg-scenario" : "bg-severity-none"}`}
                style={{ width: `${highest > 0 ? (plan.loss / highest) * 100 : 0}%` }}
              />
            </div>
            <p className="mt-1 text-sm text-muted">
              Costs {formatAmount(plan.cost)}
              {typeof budget === "number" && plan.cost > budget && ", which is over the budget"}
            </p>
          </li>
        ))}
      </ul>
    </ChartPanel>
  );
}
