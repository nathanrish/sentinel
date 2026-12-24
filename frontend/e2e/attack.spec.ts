import { expect, test } from "@playwright/test";

test("a user follows a group to a technique and its evidence", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "ATT&CK", exact: true }).click();
  await page.getByLabel("Show").selectOption("Groups");
  await page.getByRole("searchbox").fill("fancy bear");
  await page.getByRole("link", { name: "G0007" }).click();
  await expect(page.getByRole("heading", { name: "APT28" })).toBeVisible();

  await page.getByRole("link", { name: "PowerShell", exact: true }).first().click();
  await expect(page.getByText("Technique T1059.001")).toBeVisible();
  await page.getByLabel("With").selectOption("Groups (1)");
  await expect(page.getByText("Stated by MITRE ATT&CK for Enterprise")).toBeVisible();
  await expect(page.getByText("The MITRE Corporation").first()).toBeVisible();
});
