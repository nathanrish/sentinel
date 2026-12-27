import { expect, test } from "@playwright/test";

test("a user reads next week's forecast", async ({ page }) => {
  await page.goto("/command-center");
  await page.getByRole("link", { name: "KEV forecast", exact: true }).click();
  await expect(page.getByText(/^\d+ to \d+ additions$/)).toBeVisible();
  await expect(page.getByText("no forecast has been scored yet")).toBeVisible();
});

test("[P5-01.6] a user sees that the model cannot be judged yet", async ({ page }) => {
  await page.goto("/forecast");
  const reliability = page.getByRole("region", { name: "Reliability" });
  await expect(reliability.getByText(/It takes 26 scored weeks to judge the model/)).toBeVisible();
});
