import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { Experiment, ExperimentDetail, ExperimentRun } from "../api/client";
import { renderApp, stubApi } from "../test/app";

const PATH = "/api/v1/lab/experiments";
const analyst = {
  "/api/v1/session": { member: { name: "Asha", role: "analyst" }, sign_in: true },
};

const run = (changes: Partial<ExperimentRun> = {}): ExperimentRun => ({
  number: 1,
  verdict: "accepted",
  reason: "The whole interval of the gain lies above the minimum.",
  metrics: {
    candidate: 0.00774,
    baseline: 0.0083,
    gain: 0.00056,
    gain_lower: 0.00013,
    gain_upper: 0.00104,
  },
  reproduced: null,
  at: "2026-12-27T18:12:00Z",
  ...changes,
});

const experiment = (number: number, changes: Partial<Experiment> = {}): Experiment => ({
  id: `00000000-0000-4000-8000-00000000000${number}`,
  author: { name: "Ravi", kind: "person", knows_until: null },
  title: `Candidate ${number}`,
  question: "Is it better than the base rate?",
  metric: "log_loss",
  challenge: "kev-30-days",
  comparison_key: "same",
  attempt: number,
  foreknowledge: false,
  at: "2026-12-27T18:11:00Z",
  runs: [run()],
  ...changes,
});

const rejected = run({
  verdict: "not_better",
  metrics: {
    candidate: 0.00862,
    baseline: 0.0083,
    gain: -0.00032,
    gain_lower: -0.00077,
    gain_upper: 0.00014,
  },
});

async function open(experiments: Experiment[]) {
  stubApi({ ...analyst, [PATH]: experiments });
  await renderApp("/lab");
}

const row = async (title: string) =>
  within((await screen.findByRole("heading", { name: title })).closest("li") as HTMLElement);

async function compare(...titles: string[]) {
  for (const title of titles) {
    await userEvent.click((await row(title)).getByRole("checkbox", { name: /^Compare/ }));
  }
  return within(screen.getByRole("region", { name: "Comparison" }));
}

describe("research lab", () => {
  it("[L6-01.1] lists rejected, failed and unfinished experiments beside the accepted", async () => {
    await open([
      experiment(1),
      experiment(2, { runs: [rejected] }),
      experiment(3, { runs: [run({ verdict: "broken", metrics: {} })] }),
      experiment(4, { runs: [run({ verdict: "leakage", metrics: {} })] }),
      experiment(5, { runs: [] }),
    ]);
    expect((await row("Candidate 1")).getByText("Better than the baseline")).toBeVisible();
    expect((await row("Candidate 2")).getByText(/^Rejected/)).toBeVisible();
    expect((await row("Candidate 3")).getByText("The program failed")).toBeVisible();
    expect((await row("Candidate 4")).getByText(/^Refused/)).toBeVisible();
    expect((await row("Candidate 5")).getByText("Unfinished")).toBeVisible();
  });

  it("[L6-01.2] warns when the experiments used different data, and draws no chart", async () => {
    await open([experiment(1), experiment(2, { comparison_key: "other" })]);
    const comparison = await compare("Candidate 1", "Candidate 2");
    expect(comparison.getByRole("alert")).toHaveTextContent("cannot be compared");
    expect(comparison.getByRole("table")).toBeVisible();
    expect(comparison.queryByText("Like the baseline")).not.toBeInTheDocument();
  });

  it("[L6-01.10] compares gains on the same outcomes, as a chart and as a table", async () => {
    await open([experiment(1), experiment(2, { runs: [rejected] })]);
    const comparison = await compare("Candidate 1", "Candidate 2");
    expect(comparison.queryByRole("alert")).not.toBeInTheDocument();
    expect(comparison.getByText("0.00056 (0.00013 to 0.00104)")).toBeVisible();
    expect(comparison.getByText("-0.00032 (-0.00077 to 0.00014)")).toBeVisible();
    await userEvent.click(comparison.getByRole("button", { name: /^Show table/ }));
    expect(comparison.getAllByRole("row")).toHaveLength(3);
    expect(comparison.getByRole("cell", { name: "0.00862" })).toBeVisible();
  });

  it("[L6-01.10] compares no gains over different baselines", async () => {
    const other = run({ metrics: { ...run().metrics, baseline: 0.0091 } });
    await open([experiment(1), experiment(2, { runs: [other] })]);
    const comparison = await compare("Candidate 1", "Candidate 2");
    expect(comparison.getByText(/against different baselines/)).toBeVisible();
    expect(comparison.queryByText("Like the baseline")).not.toBeInTheDocument();
  });

  it("[L6-01.7] says what weakens a result", async () => {
    await open([
      experiment(1, {
        author: { name: "explorer", kind: "agent", knows_until: "2026-10-31" },
        foreknowledge: true,
        runs: [run(), run({ number: 2, reproduced: true }), run({ number: 3, reproduced: false })],
      }),
      experiment(2),
    ]);
    const doubted = await row("Candidate 1");
    expect(doubted.getByText(/may have known some of the outcomes.*31 Oct 2026/)).toBeVisible();
    expect(doubted.getByText("1 repetition of 2 came to another result.")).toBeVisible();
    expect(doubted.getByText(/explorer, an AI agent/)).toBeVisible();
    expect((await row("Candidate 2")).queryByText(/known|another result/)).not.toBeInTheDocument();
  });

  it("[L6-01.8] shows the declaration, the runs and the program", async () => {
    const detail: ExperimentDetail = {
      ...experiment(1),
      protocol: {
        question: "Is it better than the base rate?",
        metric: "log_loss",
        baseline: { kind: "base_rate" },
        failure_criterion: { minimum_gain: 0.0001, confidence: 0.95 },
        tolerance: 1e-9,
        seed: 20261227,
      },
      program: "print('row,probability')",
    };
    stubApi({ ...analyst, [`${PATH}/${detail.id}`]: detail });
    await renderApp(`/lab/${detail.id}`);
    const declared = within(
      await screen.findByRole("region", { name: "Declared before the first run" }),
    );
    expect(declared.getByText("0.0001")).toBeVisible();
    expect(declared.getByText(/^95%.*attempt 1\.$/)).toBeVisible();
    expect(within(screen.getByRole("region", { name: "Runs" })).getByText(/^Score/)).toBeVisible();
    expect(screen.getByText("print('row,probability')")).toBeVisible();
  });

  it("[L6-01.9] says how an experiment gets here when there is none", async () => {
    await open([]);
    expect(await screen.findByRole("heading", { name: "No experiments yet" })).toBeVisible();
    expect(screen.getByRole("link", { name: /^How to submit one/ })).toBeVisible();
  });

  it("[L6-01.9] keeps the experiments from visitors", async () => {
    const requests = stubApi({ "/api/v1/session": { member: null, sign_in: true } });
    await renderApp("/lab");
    expect(
      await screen.findByRole("heading", { name: "Only analysts can read the experiments" }),
    ).toBeVisible();
    expect(requests.map(({ pathname }) => pathname)).not.toContain(PATH);
  });
});
