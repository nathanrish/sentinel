import { expect, test } from "@playwright/test";

test("a user reads next week's forecast", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "KEV forecast", exact: true }).click();
  await expect(page.getByText(/^\d+ to \d+ additions$/)).toBeVisible();
  await expect(page.getByText("no forecast has been scored yet")).toBeVisible();
});
