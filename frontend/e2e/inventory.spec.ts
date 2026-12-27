import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const { inventory, plan } = JSON.parse(
  readFileSync(new URL("../src/test/crypto-inventory.json", import.meta.url), "utf8"),
);

/** Google cannot be reached here, so the answers for an analyst are made up. */
async function signIn(page: Page) {
  const list = "**/api/v1/quantum/inventories";
  await page.route("**/api/v1/session", (route) =>
    route.fulfill({ json: { member: { name: "Asha", role: "analyst" }, sign_in: true } }),
  );
  await page.route(list, (route) =>
    route.request().method() === "POST"
      ? route.fulfill({ status: 201, json: inventory })
      : route.fulfill({ json: [] }),
  );
  await page.route(`${list}/*`, (route) => route.fulfill({ json: inventory }));
  await page.route(`${list}/*/plan`, (route) => route.fulfill({ json: plan }));
}

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(violations.map(({ id, nodes }) => [id, ...nodes.map(({ target }) => target)])).toEqual([]);
}

test("[Q1-01.6] [S6-05.1] an analyst imports a bill of materials and plans the move", async ({
  page,
}) => {
  await signIn(page);
  await page.goto("/quantum/inventories");
  await page.getByLabel(/^Bill of materials/).setInputFiles({
    name: "bill.json",
    mimeType: "application/json",
    buffer: Buffer.from('{"bomFormat": "CycloneDX"}'),
  });
  await page.getByLabel("Name", { exact: true }).fill("Clinic and web shop");
  await page.getByLabel("Owner of the systems").fill("Platform team");
  await page.getByLabel("Given by").fill("Head of IT");
  await page.getByLabel("What it allows").fill("All servers");
  await page.getByLabel("Given on").fill("2026-12-01");
  await expectAccessible(page);
  await page.getByRole("button", { name: "Import" }).click();

  const horizon = page.getByRole("group", { name: /^Years until a quantum computer/ });
  await horizon.getByLabel("From").fill("8");
  await horizon.getByLabel("To").fill("20");
  await page.getByLabel("Where that range comes from").fill("Agreed by the security board");
  await page.getByRole("button", { name: "Plan the move" }).click();
  await expect(page.getByRole("region", { name: "Order of the move" })).toBeVisible();
  await expectAccessible(page);
});

test("[Q1-01.8] a stranger is told that inventories are for analysts", async ({ page }) => {
  await page.goto("/quantum/inventories");
  await expect(
    page.getByRole("heading", { name: "Only analysts can read inventories" }),
  ).toBeVisible();
  await expect(page.getByRole("form")).toHaveCount(0);
});
