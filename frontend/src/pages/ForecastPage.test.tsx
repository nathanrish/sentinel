import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { Forecast } from "../api/client";
import { forecast, forecastOverview, renderApp, stubApi } from "../test/app";

const PATH = "/api/v1/forecasts/kev-weekly";

const scored: Forecast = {
  ...forecast,
  id: "7c5e8f0a-3f0c-4b57-9a83-1f1f4f0b8a02",
  week_start: "2026-12-14",
  week_end: "2026-12-20",
  outcome: {
    count: 37,
    absolute_error: 25.77,
    log_score: 5.1,
    within_interval: false,
    scored_at: "2026-12-21T01:00:00Z",
    snapshot_sha256: "ab".repeat(32),
  },
};

function record(count: number) {
  return {
    scored: count,
    log_score: 2.688,
    mean_absolute_error: 2.99,
    coverage: 0.864,
    small_sample: count < 10,
  };
}

describe("KEV forecast", () => {
  it("[S2-05.3] shows the interval, target, cutoff, model and what is measured", async () => {
    stubApi();
    renderApp("/forecast");
    const next = within(await screen.findByRole("region", { name: "Next week" }));
    expect(next.getAllByText(/^4 to 19/)[0]).toHaveTextContent("4 to 19 additions");
    expect(next.getByText(/at least an 80% chance/)).toBeVisible();
    expect(next.getByRole("heading")).toHaveTextContent("28 Dec 2026 to 3 Jan 2027");
    expect(next.getByText("23 Dec 2026, 19:00 UTC")).toBeVisible();
    expect(next.getByText("kev-weekly-negbin13/1")).toBeVisible();
    expect(screen.getByText(/listing activity, not attacks/)).toBeVisible();
  });

  it("[S7-05.4] draws the distribution, and past weeks with forecasts apart", async () => {
    stubApi({ [PATH]: { ...forecastOverview, earlier: [scored] } });
    renderApp("/forecast");
    const next = within(await screen.findByRole("region", { name: "Next week" }));
    expect(next.getAllByTestId("probability")).toHaveLength(forecast.distribution.length);
    await userEvent.click(
      next.getByRole("button", { name: "Show table of Probability of each count" }),
    );
    expect(next.getByRole("row", { name: "3 6.0% No" })).toBeVisible();
    expect(next.getByRole("row", { name: "4 12.0% Yes" })).toBeVisible();

    const past = within(await screen.findByRole("region", { name: "Past weeks and forecasts" }));
    expect(
      past.getByText(/Bars are observed counts\. Outlined ranges are forecasts/),
    ).toBeVisible();
    await userEvent.click(past.getByRole("button", { name: /^Show table/ }));
    expect(past.getByRole("row", { name: "14 Dec 2026 1 4 to 19" })).toBeVisible();
    expect(past.getByRole("row", { name: "30 Nov 2026 1 None issued" })).toBeVisible();
  });

  it.each([
    [0, "no forecast has been scored yet"],
    [9, "only 9 scored so far"],
  ])("[S2-05.4] warns that %i scored forecasts are a small sample", async (count, warning) => {
    stubApi({ [PATH]: { ...forecastOverview, track_record: record(count) } });
    renderApp("/forecast");
    expect(await screen.findByText(new RegExp(warning))).toBeVisible();
  });

  it("[S2-05.4] stops warning at 10 scored forecasts", async () => {
    stubApi({ [PATH]: { ...forecastOverview, track_record: record(10) } });
    renderApp("/forecast");
    expect(await screen.findByText("86%")).toBeVisible();
    expect(screen.queryByText("Small sample:")).not.toBeInTheDocument();
  });

  it("shows earlier results, open weeks and corrections", async () => {
    const corrected = {
      ...forecast,
      week_start: "2026-12-21",
      week_end: "2026-12-27",
      corrections: [{ recorded_at: "2026-12-22T10:00:00Z", explanation: "A note." }],
    };
    stubApi({ [PATH]: { ...forecastOverview, earlier: [corrected, scored] } });
    renderApp("/forecast");
    const table = within(await screen.findByRole("table"));
    const [, open, finished] = table.getAllByRole("row");
    expect(open).toHaveTextContent("Awaiting the result");
    expect(open).toHaveTextContent("Correction, 22 Dec 2026: A note.");
    expect(finished).toHaveTextContent("37Outside the range");
  });

  it("says why a forecast was withheld", async () => {
    const withheld = { recorded_at: "2026-12-24T19:00:00Z", reason: "KEV is old." };
    stubApi({ [PATH]: { ...forecastOverview, next: null, withheld } });
    renderApp("/forecast");
    expect(await screen.findByText(/KEV is old\./)).toBeVisible();
    expect(
      screen.getByRole("heading", { name: "No forecast for the week of 28 Dec 2026" }),
    ).toBeVisible();
  });
});
