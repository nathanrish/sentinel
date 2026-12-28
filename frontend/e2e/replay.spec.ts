import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(violations.map(({ id, nodes }) => [id, ...nodes.map(({ target }) => target)])).toEqual([]);
}

test("[O4-01.2] [S6-05.1] a user replays a forecast and opens the file behind it", async ({
  page,
}) => {
  // No week has ended since the test server issued its forecast, so the result alone is made up.
  await page.route("**/api/v1/replay?*", async (route) => {
    const response = await route.fetch();
    const replay = await response.json();
    replay.forecasts[0].outcome = {
      count: replay.forecasts[0].lower,
      absolute_error: 1,
      log_score: 2,
      within_interval: true,
      scored_at: replay.at,
      snapshot_sha256: "ab".repeat(32),
    };
    await route.fulfill({ response, json: replay });
  });
  await page.goto("/forecast");
  await page
    .getByRole("link", { name: /^What was known then/ })
    .first()
    .click();
  await expect(page.getByRole("heading", { level: 1, name: "Look back" })).toBeVisible();
  const issued = page.getByRole("region", { name: "Forecasts issued by then" });
  await expect(issued.getByText("Inside the range")).toBeVisible();
  await expectAccessible(page);

  await issued.getByRole("link", { name: /^File behind it/ }).click();
  await expect(page.getByText("The model gives the same forecast again.")).toBeVisible();
  await expectAccessible(page);
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download the file" }).click();
  const file = readFileSync(await (await download).path());
  const hash = createHash("sha256").update(file).digest("hex");
  await expect(page.getByRole("region", { name: "The file", exact: true })).toContainText(hash);
});
