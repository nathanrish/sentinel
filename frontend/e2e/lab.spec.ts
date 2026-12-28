import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const experiment = (attempt: number, comparison_key: string) => ({
  id: `00000000-0000-4000-8000-00000000000${attempt}`,
  author: { name: "explorer", kind: "agent", knows_until: "2026-10-31" },
  title: `Candidate ${attempt}`,
  question: `Question ${attempt}`,
  metric: "log_loss",
  challenge: "kev-30-days",
  comparison_key,
  attempt,
  foreknowledge: true,
  at: "2026-12-27T18:11:00Z",
  runs: [
    {
      number: 1,
      verdict: attempt === 1 ? "accepted" : "not_better",
      reason: "The interval decides.",
      metrics: {
        candidate: 0.0077,
        baseline: 0.0083,
        gain: 0.0006,
        gain_lower: 0.0001,
        gain_upper: 0.001,
      },
      reproduced: null,
      at: "2026-12-27T18:12:00Z",
    },
  ],
});

test("[L6-01.2] [L6-01.10] [S6-05.1] an analyst compares experiments", async ({ page }) => {
  // Google cannot be reached here, so the answers for an analyst are made up.
  await page.route("**/api/v1/session", (route) =>
    route.fulfill({ json: { member: { name: "Asha", role: "analyst" }, sign_in: true } }),
  );
  await page.route("**/api/v1/lab/experiments", (route) =>
    route.fulfill({ json: [experiment(1, "a"), experiment(2, "a"), experiment(3, "b")] }),
  );
  const expectAccessible = async () => {
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(violations.map(({ id, nodes }) => [id, nodes.length])).toEqual([]);
  };

  await page.goto("/lab");
  await page.getByRole("checkbox", { name: "Compare Candidate 1" }).check();
  await page.getByRole("checkbox", { name: "Compare Candidate 2" }).check();
  const comparison = page.getByRole("region", { name: "Comparison" });
  await expect(comparison.getByRole("button", { name: /^Show table/ })).toBeVisible();
  await expectAccessible();
  await page.getByRole("checkbox", { name: "Compare Candidate 3" }).check();
  await expect(comparison.getByRole("alert")).toContainText("cannot be compared");
  await expectAccessible();
  await page.reload();
  await expect(comparison.getByRole("alert")).toBeVisible();
});
