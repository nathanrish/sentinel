import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { ModelRegistry, PromotionRequest } from "../api/client";
import { failure, forecastOverview, renderApp, stubApi } from "../test/app";

const PATH = "/api/v1/models/kev-30-days";
const model = (version: string, trained_until: string) => ({
  version,
  trained_until,
  dataset_sha256: "ab12".repeat(16),
});
const FIRST: ModelRegistry = {
  serving: "logistic/1",
  models: [model("logistic/1", "2026-06-30"), model("logistic/2", "2026-11-30")],
  promotions: [],
};
const SECOND: ModelRegistry = {
  ...FIRST,
  serving: "logistic/2",
  promotions: [
    {
      model_version: "logistic/2",
      replaces: "logistic/1",
      reason: "Newer data",
      author: "Ravi",
      at: "2026-12-27T18:00:00Z",
    },
  ],
};
const as = (role: string) => ({
  "/api/v1/session": { member: { name: "Asha", role }, sign_in: true },
});
const card = async (name: string) =>
  within((await screen.findByRole("heading", { name })).closest("li") as HTMLElement);

describe("forecasting models", () => {
  it("[L5-01.6] shows an analyst which model serves, and who decided it", async () => {
    stubApi({ ...as("analyst"), [PATH]: SECOND });
    await renderApp("/models");
    expect((await card("logistic/2")).getByText("Makes the next forecast")).toBeVisible();
    expect((await card("logistic/1")).queryByText("Makes the next forecast")).toBeNull();
    const history = within(screen.getByRole("region", { name: "Who decided" }));
    expect(history.getByText("Newer data")).toBeVisible();
    expect(history.getByText(/^Ravi, 27 Dec 2026/)).toBeVisible();
    expect(screen.queryByRole("button", { name: /serve|Go back/ })).not.toBeInTheDocument();
  });

  it.each([
    ["analyst", 1],
    ["viewer", 0],
  ])("[L5-01.6] links the models on the forecast page for a %s: %i", async (role, count) => {
    stubApi({ ...as(role), "/api/v1/forecasts/kev-weekly": forecastOverview });
    await renderApp("/forecast");
    await screen.findByRole("region", { name: "Next week" });
    expect(screen.queryAllByRole("link", { name: /^Models that forecast/ })).toHaveLength(count);
  });

  it("[L5-01.6] asks the server for nothing on behalf of a viewer", async () => {
    const requests = stubApi(as("viewer"));
    await renderApp("/models");
    expect(
      await screen.findByRole("heading", { name: "Only analysts can read the models" }),
    ).toBeVisible();
    expect(requests.map(({ pathname }) => pathname)).not.toContain(PATH);
  });

  it.each([
    [FIRST, SECOND, "logistic/2", "Let this model serve"],
    [SECOND, { ...SECOND, serving: "logistic/1" }, "logistic/1", "Go back to this model"],
  ])("[L5-01.7] lets an administrator choose a model (%#)", async (before, after, name, button) => {
    const sent: PromotionRequest[] = [];
    stubApi({
      ...as("administrator"),
      [PATH]: before,
      [`${PATH}/promotions`]: async (_: URL, request: Request) => {
        sent.push(await request.json());
        return { status: 201, body: after };
      },
    });
    await renderApp("/models");
    await userEvent.click((await card(name)).getByRole("button", { name: button }));
    const form = within(screen.getByRole("form"));
    await userEvent.click(form.getByRole("button", { name: "Let it serve" }));
    expect(sent).toHaveLength(0);
    await userEvent.type(form.getByLabelText("Reason"), "It is better");
    await userEvent.click(form.getByRole("button", { name: "Let it serve" }));
    expect(await screen.findByText(`${name} makes the next forecast.`)).toBeVisible();
    expect(sent).toEqual([
      { model_version: name, replaces: before.serving, reason: "It is better" },
    ]);
  });

  it("[L5-01.8] says why a promotion was refused, and loads the current state", async () => {
    const answers = [FIRST, SECOND];
    stubApi({
      ...as("administrator"),
      [PATH]: () => answers.shift() ?? SECOND,
      [`${PATH}/promotions`]: failure(409, "logistic/2 serves by now."),
    });
    await renderApp("/models");
    const first = await card("logistic/2");
    await userEvent.click(first.getByRole("button", { name: "Let this model serve" }));
    await userEvent.type(screen.getByLabelText("Reason"), "It is better");
    await userEvent.click(screen.getByRole("button", { name: "Let it serve" }));
    expect(await screen.findByText("Newer data")).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Nothing was changed: logistic/2 serves by now.",
    );
  });
});
