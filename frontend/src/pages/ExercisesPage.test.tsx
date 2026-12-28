import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { EXERCISE_PATH, exerciseRun, renderApp, stubApi } from "../test/app";

const { exercise } = exerciseRun;
const player = async () => within(await screen.findByRole("region", { name: "Play it through" }));

describe("tabletop exercises", () => {
  it("[C4-01.3] labels an exercise a scenario with made-up numbers", async () => {
    stubApi();
    await renderApp("/exercises");
    await player();
    expect(screen.getByText("This is a scenario, not a forecast.")).toBeVisible();
    expect(screen.getByText(/numbers are made up and describe no real organisation/)).toBeVisible();
    expect(screen.getByText(exercise.goal)).toBeVisible();
    const shares = within(screen.getByRole("region", { name: "How often the team is in time" }));
    expect(shares.getByText("52%")).toBeVisible();
    await userEvent.click(shares.getByRole("button", { name: /^Show table/ }));
    expect(
      shares.getByRole("row", { name: "Not noticed before it is too late 38%" }),
    ).toBeVisible();
  });

  it("[C4-01.4] plays one run event by event", async () => {
    stubApi();
    await renderApp(`/exercises/${exercise.id}`);
    const play = await player();
    expect(play.getAllByTestId("event")).toHaveLength(1);
    const [first] = exercise.stages;
    expect(play.getByText(first?.signs ?? "")).toBeVisible();
    for (const question of first?.questions ?? []) {
      expect(play.getByText(question)).toBeVisible();
    }
    await userEvent.click(play.getByRole("button", { name: "What happens next?" }));
    expect(play.getAllByTestId("event")).toHaveLength(2);
    expect(
      play.getByRole("heading", {
        name: "The intruder reaches a new stage: Access to more accounts",
      }),
    ).toBeVisible();
    expect(play.queryByText(/Too late/)).not.toBeInTheDocument();
    await userEvent.click(play.getByRole("button", { name: "Show everything" }));
    expect(
      play.getAllByTestId("event").map((event) => event.querySelector("p")?.textContent),
    ).toEqual(["Day 0", "Day 1", "Day 12", "Day 19", "Day 20"]);
    expect(play.getByText(`Too late: ${exercise.goal}`)).toBeVisible();
  });

  it("[C4-01.5] lists every assumption with the result at both ends of its range", async () => {
    stubApi();
    await renderApp("/exercises");
    await player();
    const rows = screen.getAllByTestId("assumption").map((row) => within(row));
    expect(rows).toHaveLength(exercise.assumptions.length);
    expect(rows[0]?.getByText(/^The intruder needs/)).toBeVisible();
    expect(rows[0]?.getByText("17% stopped in time")).toBeVisible();
    expect(rows[0]?.getByText("84% stopped in time")).toBeVisible();
    for (const row of rows) {
      expect(row.getByText("At the low end")).toBeVisible();
      expect(row.getByText("At the high end")).toBeVisible();
    }
    for (const statement of exerciseRun.model_assumptions) {
      expect(screen.getByText(statement)).toBeVisible();
    }
  });

  it("[C4-01.6] keeps the course of events in the address", async () => {
    const requests = stubApi({ [EXERCISE_PATH]: { ...exerciseRun, seed: 7 } });
    await renderApp(`/exercises/${exercise.id}?course=7`);
    const play = await player();
    const seeds = () =>
      requests.filter(({ pathname }) => pathname === EXERCISE_PATH).map((url) => url.search);
    expect(seeds()).toEqual(["?seed=7"]);
    await userEvent.click(play.getByRole("button", { name: "Show everything" }));
    await userEvent.click(play.getByRole("button", { name: "Another course of events" }));
    expect(seeds()).toEqual(["?seed=7", "?seed=8"]);
  });

  it("ignores a course that does not exist", async () => {
    const requests = stubApi();
    await renderApp(`/exercises/${exercise.id}?course=-3`);
    await player();
    expect(requests.find(({ pathname }) => pathname === EXERCISE_PATH)?.search).toBe("?seed=1");
  });
});
