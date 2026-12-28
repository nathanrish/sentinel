import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { NewInventory, PlanningAssumptions } from "../api/client";
import { describeMargin } from "../quantum/margin";
import {
  cryptoInventory,
  failure,
  INVENTORY_PATH,
  migrationPlan,
  renderApp,
  stubApi,
  systemCycle,
} from "../test/app";

const LIST = "/api/v1/quantum/inventories";
const PAGE = `/quantum/inventories/${cryptoInventory.id}`;
const as = (role: string) => ({
  "/api/v1/session": { member: { name: "Asha", role }, sign_in: true },
});

const region = async (name: string) => within(await screen.findByRole("region", { name }));
const years = (name: RegExp) => within(screen.getByRole("group", { name }));

describe("import of an inventory", () => {
  async function fill(text: string) {
    await screen.findByRole("form", { name: "Import an inventory" });
    const file = new File([text], "bill.json", { type: "application/json" });
    await userEvent.upload(screen.getByLabelText(/^Bill of materials/), file);
    await userEvent.type(screen.getByLabelText("Name"), "Web shop");
    await userEvent.type(screen.getByLabelText("Owner of the systems"), "Shop team");
    await userEvent.type(screen.getByLabelText("Given by"), "Head of IT");
    await userEvent.type(screen.getByLabelText("What it allows"), "The web shop");
    await userEvent.type(screen.getByLabelText("Given on"), "2026-12-01");
    // Not a click: jsdom takes a required file field for empty after an upload.
    fireEvent.submit(screen.getByRole("form"));
  }

  it("[Q1-01.6] sends the bill with its authorisation and opens the inventory", async () => {
    const sent: NewInventory[] = [];
    stubApi({
      ...as("analyst"),
      [LIST]: async (_: URL, request: Request) => {
        if (request.method === "GET") {
          return [];
        }
        sent.push(await request.json());
        return { status: 201, body: cryptoInventory };
      },
    });
    await renderApp("/quantum/inventories");
    await fill('{"bomFormat": "CycloneDX"}');
    expect(await screen.findByRole("heading", { name: cryptoInventory.name })).toBeVisible();
    expect(sent).toEqual([
      {
        name: "Web shop",
        owner: "Shop team",
        authorisation: {
          given_by: "Head of IT",
          scope: "The web shop",
          given_on: "2026-12-01",
          valid_until: null,
        },
        bill: { bomFormat: "CycloneDX" },
      },
    ]);
  });

  it.each([
    ["not JSON", "Nothing was imported: The file is not JSON."],
    ["[]", "Nothing was imported: The file holds no bill of materials."],
    ["{}", "Nothing was imported: The bill of materials cannot be read."],
  ])("[Q1-01.7] says why it cannot read %s", async (text, reason) => {
    stubApi({
      ...as("analyst"),
      [LIST]: (_: URL, request: Request) =>
        request.method === "GET" ? [] : failure(422, "The bill of materials cannot be read."),
    });
    await renderApp("/quantum/inventories");
    await fill(text);
    expect(await screen.findByRole("alert")).toHaveTextContent(reason);
    expect(screen.getByLabelText("Name")).toHaveValue("Web shop");
  });

  it.each(["/quantum/inventories", PAGE])(
    "[Q1-01.8] tells viewers and strangers who may read %s",
    async (address) => {
      const requests = stubApi(as("viewer"));
      const { unmount } = await renderApp(address);
      expect(await screen.findByText(/An administrator can make you an analyst/)).toBeVisible();
      unmount();
      const strangers = stubApi({ "/api/v1/session": { member: null, sign_in: true } });
      await renderApp(address);
      const main = within(screen.getByRole("main"));
      expect(await main.findByRole("link", { name: "Sign in with Google" })).toBeVisible();
      for (const { pathname } of [...requests, ...strangers]) {
        expect(pathname).not.toContain(LIST);
      }
    },
  );
});

describe("migration plan", () => {
  async function plan() {
    await screen.findByRole("form", { name: "Your assumptions" });
    await userEvent.type(years(/^Years until a quantum computer/).getByLabelText("From"), "8");
    await userEvent.type(years(/^Years until a quantum computer/).getByLabelText("To"), "20");
    await userEvent.type(screen.getByLabelText("Where that range comes from"), "The board");
    await userEvent.click(screen.getByRole("button", { name: "Plan the move" }));
  }

  it("[Q4-01.2] takes edited assumptions and says that it predicts nothing", async () => {
    const sent: PlanningAssumptions[] = [];
    stubApi({
      ...as("analyst"),
      [`${INVENTORY_PATH}/plan`]: async (_: URL, request: Request) => {
        sent.push(await request.json());
        return migrationPlan;
      },
    });
    await renderApp(PAGE);
    await screen.findByRole("form", { name: "Your assumptions" });
    expect(screen.getByText(/It does not predict quantum computers/)).toBeVisible();
    await userEvent.type(years(/secret for Patient archive$/).getByLabelText("From"), "25");
    await userEvent.type(years(/secret for Patient archive$/).getByLabelText("To"), "30");
    await userEvent.type(years(/move takes for every other/).getByLabelText("To"), "2");
    await plan();
    await region("Order of the move");
    expect(sent[0]).toMatchObject({ horizon: { low: 8, high: 20 }, horizon_basis: "The board" });
    expect(sent[0]?.needs).toContainEqual({
      system: "Patient archive",
      secret_for: { low: 25, high: 30 },
      move_takes: { low: 2, high: 2 },
    });
    expect(sent[0]?.needs).toContainEqual({
      system: "Appointments",
      secret_for: null,
      move_takes: { low: 2, high: 2 },
    });

    expect(screen.queryByText(/^You changed the assumptions/)).not.toBeInTheDocument();
    await userEvent.type(years(/secret for Appointments$/).getByLabelText("To"), "3");
    expect(screen.getByText(/^You changed the assumptions/)).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Plan the move" }));
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(screen.queryByText(/^You changed the assumptions/)).not.toBeInTheDocument();
  });

  it("refuses a range that runs backwards", async () => {
    stubApi(as("analyst"));
    await renderApp(PAGE);
    await screen.findByRole("form", { name: "Your assumptions" });
    await userEvent.type(years(/secret for Patient archive$/).getByLabelText("From"), "9");
    await userEvent.type(years(/secret for Patient archive$/).getByLabelText("To"), "3");
    await plan();
    expect(screen.getByRole("alert")).toHaveTextContent("Patient archive, secrecy");
  });

  it("[Q4-01.3] shows a system without years as unknown", async () => {
    stubApi(as("analyst"));
    await renderApp(PAGE);
    await plan();
    const steps = await region("Order of the move");
    const item = steps.getByRole("heading", { name: "Appointments" }).closest("li");
    expect(item).toHaveTextContent(/Unknown.*Nobody entered all the years/);
    expect(item).not.toHaveTextContent(/In time/);
  });

  it("[Q5-01.5] shows the steps in order, and what no step covers", async () => {
    stubApi(as("analyst"));
    await renderApp(PAGE);
    await plan();
    const steps = await region("Order of the move");
    const names = new Map(cryptoInventory.inventory.systems.map(({ ref, name }) => [ref, name]));
    expect(steps.getAllByRole("heading", { level: 4 }).map((item) => item.textContent)).toEqual(
      migrationPlan.steps.map(({ system }) => names.get(system)),
    );
    expect(steps.getAllByText("After tls-library")).toHaveLength(2);
    expect((await region("Weak today")).getByText("database")).toBeVisible();
    expect((await region("Still to clarify")).getByText("printer")).toBeVisible();
    expect((await region("Not covered by a step")).getByText("RSA-1024")).toBeVisible();
    await userEvent.click(steps.getByRole("button", { name: /^Show table/ }));
    expect(steps.getAllByRole("row")).toHaveLength(migrationPlan.steps.length + 1);
  });

  it("[Q5-01.6] names the systems that have to move together", async () => {
    stubApi({
      ...as("analyst"),
      [`${INVENTORY_PATH}/plan`]: { ...migrationPlan, steps: [], cycle: systemCycle },
    });
    await renderApp(PAGE);
    await plan();
    const circle = await region("These systems have to move together");
    expect(circle.getAllByRole("listitem")).toHaveLength(systemCycle.length);
    expect(screen.queryByRole("region", { name: "Order of the move" })).not.toBeInTheDocument();
  });
});

describe("years left to begin", () => {
  it.each([
    [null, "Nobody entered all the years that it needs"],
    [{ low: -26, high: -7 }, "The move should have begun 7 to 26 years ago"],
    [{ low: -1, high: -1 }, "The move should have begun 1 year ago"],
    [{ low: -5, high: 14 }, "From 5 years too late to 14 years left to begin"],
    [{ low: 0, high: 2.5 }, "0 to 2.5 years left to begin"],
    [{ low: 4, high: 4 }, "4 years left to begin"],
  ])("%o: %s", (margin, text) => {
    expect(describeMargin(margin)).toBe(text);
  });
});
