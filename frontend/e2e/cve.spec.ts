import { expect, test } from "@playwright/test";

test("[S3-04.1] a user finds a CVE outside KEV and sees who scored it", async ({ page }) => {
  await page.goto("/vulnerabilities");
  await page.getByLabel("Show").selectOption("All CVEs");
  await page.getByRole("searchbox").fill("gotenberg");
  await expect(page.getByText("1 to 1 of 1, newest first")).toBeVisible();

  await page.getByRole("link", { name: "CVE-2026-35458" }).click();
  await expect(page.getByRole("heading", { name: "CVE-2026-35458" })).toBeVisible();
  await expect(page.getByText("GitHub_M").first()).toBeVisible();
  await expect(page.getByText("0.61%").first()).toBeVisible();
  await expect(page.getByText("New model", { exact: true })).toBeVisible();
});
