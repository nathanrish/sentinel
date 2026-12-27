import { expect, test } from "@playwright/test";

test("[C3-01.3] a user compares defences in the example scenario", async ({ page }) => {
  await page.goto("/command-center");
  await page.getByRole("link", { name: "Defence scenarios", exact: true }).click();
  const result = page.getByRole("region", { name: "Result" });
  await expect(result.getByText("This is a scenario, not a forecast.")).toBeVisible();
  await expect(result.getByText(/numbers are made up/)).toBeVisible();
  await expect(page.getByTestId("assumption")).toHaveCount(4);
});
