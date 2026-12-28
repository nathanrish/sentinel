import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { ScenarioExample, ScenarioLimit } from "../api/client";
import { renderApp, scenarioExample, stubApi } from "../test/app";

const PATH = "/api/v1/scenarios/example";
const { scenario, result } = scenarioExample;

async function show(example: ScenarioExample = scenarioExample) {
  stubApi({ [PATH]: example });
  await renderApp("/scenarios");
  return within(await screen.findByRole("region", { name: "Result" }));
}

const assumptions = () => screen.getAllByTestId("assumption").map((item) => within(item));

describe("defence scenarios", () => {
  it("[C3-01.3] labels the result a scenario and not a forecast", async () => {
    const panel = await show();
    expect(panel.getByText("This is a scenario, not a forecast.")).toBeVisible();
    expect(panel.getByText("Patch within a week + Monitor sign-ins and hosts")).toBeVisible();
    expect(panel.getByText(/^650/).closest("dd")).toHaveTextContent("650 falls to 265.5");
    expect(panel.getByText(/least loss in 7 of the 8 changes/)).toBeVisible();
  });

  it("[C3-01.7] says that the numbers of the example are made up", async () => {
    const panel = await show();
    expect(panel.getByText(/numbers are made up and describe no real organisation/)).toBeVisible();
  });

  it("[C3-01.5] lists every assumption with what changes at both ends of its range", async () => {
    await show();
    const rows = assumptions();
    expect(rows).toHaveLength(scenario.assumptions.length);
    for (const row of rows) {
      expect(row.getByText("At the low end")).toBeVisible();
      expect(row.getByText("At the high end")).toBeVisible();
      expect(row.getByText("Basis: Made up for this example.")).toBeVisible();
    }
    // The assumption that moves the loss most comes first.
    expect(rows[0]?.getByText(/^Without new measures/)).toBeVisible();
    expect(rows[0]?.getByText("119 left")).toBeVisible();
    expect(rows[0]?.getByText("444 left")).toBeVisible();
    expect(rows[0]?.getAllByText("The same plan is best.")).toHaveLength(2);
    expect(
      screen.getByText("“Separate the network” would be better and leave 5.5 less."),
    ).toBeVisible();
    expect(
      screen.getByText("“Patch within a week” would leave as little for 50 less cost."),
    ).toBeVisible();
    for (const statement of result.model_assumptions) {
      expect(screen.getByText(statement)).toBeVisible();
    }
  });

  it("[C3-01.5] names the limits that the plan breaks when an assumption changes", async () => {
    const limit: ScenarioLimit = { kind: "least_reduction", about: ["stolen-passwords"] };
    await show({
      scenario: {
        ...scenario,
        threats: scenario.threats.map((threat) => ({ ...threat, least_reduction: 0.3 })),
      },
      result: {
        ...result,
        shifts: result.shifts.map((shift, index) =>
          index < 2
            ? {
                ...shift,
                kept_breaks: [limit],
                regret: null,
                best: index === 0 ? shift.best : null,
              }
            : shift,
        ),
      },
    });
    const text = "The loss from “Use of stolen passwords” has to fall by at least 30%.";
    expect(
      screen.getByText(
        `The plan breaks a limit: ${text} “Patch within a week” and “Monitor sign-ins and hosts” would be best.`,
      ),
    ).toBeVisible();
    expect(
      screen.getByText(`The plan breaks a limit: ${text} No other combination meets every limit.`),
    ).toBeVisible();
  });

  it("[C3-01.6] names the limits that clash, and shows no plan", async () => {
    const panel = await show({
      scenario: { ...scenario, limits: { ...scenario.limits, budget: 70 } },
      result: {
        ...result,
        best: null,
        shifts: [],
        conflict: [
          { kind: "budget", about: [] },
          { kind: "required", about: ["segments"] },
          { kind: "exclusive", about: ["segments", "monitoring"] },
        ],
      },
    });
    expect(panel.getByRole("heading", { name: /^No combination of measures/ })).toBeVisible();
    expect(panel.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "The budget is 70 thousand euros a year.",
      "“Separate the network” is required.",
      "Only one of “Separate the network” and “Monitor sign-ins and hosts” can be taken.",
    ]);
    expect(screen.queryByText("Best plan within the limits")).not.toBeInTheDocument();
    expect(screen.queryByText(/in the plan/)).not.toBeInTheDocument();
    expect(screen.queryByText("At the low end")).not.toBeInTheDocument();
    expect(assumptions()).toHaveLength(scenario.assumptions.length);
    expect(screen.getByText("Costs 80, which is over the budget")).toBeVisible();
  });

  it("compares the plan with each measure alone, and gives every effect in a table", async () => {
    await show();
    expect(screen.getAllByTestId("plan").map((plan) => plan.textContent)).toEqual([
      "No measures650Costs 0",
      "“Monitor sign-ins and hosts”457.5Costs 50",
      "“Separate the network”435Costs 80",
      "“Patch within a week”410Costs 60",
      "“Patch within a week” and “Monitor sign-ins and hosts”265.5Costs 110",
    ]);
    expect(screen.getAllByTestId("effect")).toHaveLength(scenario.effects.length);
    const map = within(screen.getByRole("region", { name: "What each measure is assumed to do" }));
    await userEvent.click(map.getByRole("button", { name: /^Show table/ }));
    expect(
      map.getByRole("row", {
        name: "Patch within a week Intrusion through exposed systems 40% 60% 75%",
      }),
    ).toBeVisible();
  });
});
