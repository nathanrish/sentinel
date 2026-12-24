import { expect, test } from "@playwright/test";

test("[S1-07.8] a user searches, opens a CVE and follows its evidence", async ({ page }) => {
  await page.goto("/vulnerabilities");
  await expect(page.getByText("1 to 25 of 1,867, newest first")).toBeVisible();

  await page.getByRole("searchbox").fill("catdv");
  await expect(page).toHaveURL(/search=catdv/);
  await expect(page.getByText("1 to 2 of 2, newest first")).toBeVisible();

  await page.getByRole("link", { name: "CVE-2026-156442" }).click();
  await expect(page.getByRole("heading", { name: "CVE-2026-156442" })).toBeVisible();
  await expect(page.getByText("Listed as exploited")).toBeVisible();
  await expect(
    page.getByRole("link", { name: "CISA Known Exploited Vulnerabilities" }),
  ).toHaveAttribute("href", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog");

  await page.goBack();
  await expect(page.getByRole("searchbox")).toHaveValue("catdv");
});
