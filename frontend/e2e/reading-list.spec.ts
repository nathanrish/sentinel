import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("[O5-01.7] [S6-05.1] an analyst goes from the list to a CVE", async ({ page }) => {
  // Google cannot be reached here, so the session and the list are made up. The CVEs are real.
  await page.route("**/api/v1/session", (route) =>
    route.fulfill({ json: { member: { name: "Asha", role: "analyst" }, sign_in: true } }),
  );
  await page.route("**/api/v1/reading-list", async (route) => {
    const response = await page.request.get("/api/v1/vulnerabilities?limit=3");
    const { items } = await response.json();
    await route.fulfill({
      json: {
        share: 0.05,
        model_version: "kev-30d-logistic/1",
        tested: {
          first_day: "2025-07-01",
          last_day: "2026-11-24",
          listed: 134,
          found: 62,
          found_by_epss: 41,
        },
        live: null,
        days: [
          {
            published_on: "2026-12-26",
            model_version: "kev-30d-logistic/1",
            issued_at: "2026-12-27T15:40:00Z",
            published: 60,
            items: items.map((item: { cve_id: string }) => ({
              cve_id: item.cve_id,
              vulnerability: item,
            })),
          },
        ],
        missing: [],
      },
    });
  });
  await page.goto("/command-center");
  await page.getByRole("link", { name: "Reading list" }).click();
  const first = page
    .getByRole("region", { name: "Published on 26 Dec 2026" })
    .getByRole("link", { name: /^CVE-/ })
    .first();
  await expect(first).toBeVisible();
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  expect(violations.map(({ id, nodes }) => [id, nodes.length])).toEqual([]);
  const id = await first.innerText();
  await first.click();
  await expect(page.getByRole("heading", { name: id })).toBeVisible();
});
