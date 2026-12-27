import type { AssumptionShift, DefencePlan, Scenario, ScenarioLimit } from "../api/client";
import { formatShare } from "../format";

const amountFormat = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 1 });
const smallFormat = new Intl.NumberFormat("en-GB", { maximumSignificantDigits: 2 });

export const formatAmount = (value: number) =>
  (Math.abs(value) < 1 ? smallFormat : amountFormat).format(value);

const listFormat = new Intl.ListFormat("en-GB", { type: "conjunction" });

const nameOf = (items: { id: string; name: string }[], id: string) =>
  items.find((item) => item.id === id)?.name ?? id;

export const measureName = (scenario: Scenario, id: string) => nameOf(scenario.measures, id);
export const threatName = (scenario: Scenario, id: string) => nameOf(scenario.threats, id);

export const planName = (scenario: Scenario, { measures }: DefencePlan) =>
  measures.length > 0
    ? listFormat.format(measures.map((id) => `“${measureName(scenario, id)}”`))
    : "No measures";

export function describeLimit(scenario: Scenario, { kind, about }: ScenarioLimit): string {
  switch (kind) {
    case "budget":
      return `The budget is ${formatAmount(scenario.limits.budget ?? 0)} ${scenario.cost_unit}.`;
    case "required":
      return `${listFormat.format(about.map((id) => `“${measureName(scenario, id)}”`))} is required.`;
    case "exclusive":
      return `Only one of ${listFormat.format(about.map((id) => `“${measureName(scenario, id)}”`))} can be taken.`;
    case "least_reduction": {
      const threat = scenario.threats.find(({ id }) => id === about[0]);
      return `The loss from “${threat?.name ?? about[0]}” has to fall by at least ${formatShare(threat?.least_reduction)}.`;
    }
  }
}

/** Whether the plan still leaves the least loss within the limits. */
export const holds = ({ kept_breaks, regret }: AssumptionShift) =>
  kept_breaks.length === 0 && regret !== null && regret < 1e-6;

/** What one end of an assumption's range means for the plan. */
export function describeShift(scenario: Scenario, shift: AssumptionShift): string {
  const { kept, kept_breaks, best, regret } = shift;
  if (kept_breaks.length > 0) {
    const broken = kept_breaks.map((limit) => describeLimit(scenario, limit)).join(" ");
    return best
      ? `The plan breaks a limit: ${broken} ${planName(scenario, best)} would be best.`
      : `The plan breaks a limit: ${broken} No other combination meets every limit.`;
  }
  if (!best || best.measures.join() === kept.measures.join()) {
    return "The same plan is best.";
  }
  if (holds(shift)) {
    return `${planName(scenario, best)} would leave as little for ${formatAmount(kept.cost - best.cost)} less cost.`;
  }
  return `${planName(scenario, best)} would be better and leave ${formatAmount(regret ?? 0)} less.`;
}
