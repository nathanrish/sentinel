import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const version = (number: number) => ({
  version: `kev-30-days-logistic/${number}`,
  trained_until: "2026-11-30",
  dataset_sha256: "ab12".repeat(16),
});

test("[L5-01.7] [S6-05.1] an administrator promotes a model", async ({ page }) => {
  // Google cannot be reached here, so the answers for an administrator are made up.
  const registry = { serving: version(1).version, models: [version(1), version(2)] };
  await page.route("**/api/v1/session", (route) =>
    route.fulfill({ json: { member: { name: "Asha", role: "administrator" }, sign_in: true } }),
  );
  await page.route("**/api/v1/models/kev-30-days", (route) =>
    route.fulfill({ json: { ...registry, promotions: [] } }),
  );
  await page.route("**/api/v1/models/kev-30-days/promotions", (route) => {
    const { model_version, replaces, reason } = route.request().postDataJSON();
    const promotion = {
      model_version,
      replaces,
      reason,
      author: "Asha",
      at: "2026-12-27T19:00:00Z",
    };
    return route.fulfill({
      status: 201,
      json: { ...registry, serving: model_version, promotions: [promotion] },
    });
  });
  const expectAccessible = async () => {
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(violations.map(({ id, nodes }) => [id, nodes.length])).toEqual([]);
  };

  await page.goto("/models");
  await page.getByRole("button", { name: "Let this model serve" }).click();
  await page.getByLabel("Reason").fill("Trained on newer data, better in the declared test");
  await expectAccessible();
  await page.getByRole("button", { name: "Let it serve" }).click();
  await expect(page.getByRole("region", { name: "Who decided" })).toContainText("Asha");
  await expect(page.getByRole("button", { name: "Go back to this model" })).toBeVisible();
  await expectAccessible();
});
