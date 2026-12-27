import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("[S7-06.6] a visitor scrolls through the front page into the command center", async ({
  page,
}) => {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("the few that attackers use");
  await expect(page.getByRole("heading", { name: /vulnerabilities on record$/ })).toBeVisible();
  const end = page.getByRole("heading", { name: "See what is exploited today" });
  await end.scrollIntoViewIfNeeded();
  await expect(end).toBeInViewport();
  await page.getByRole("link", { name: "Open the command center" }).last().click();
  await expect(page.getByRole("heading", { level: 1, name: "Command center" })).toBeVisible();
  expect(problems).toEqual([]);
});

test.describe("with reduced motion", () => {
  test.use({ contextOptions: { reducedMotion: "reduce" } });

  test("[S6-05.1] the front page has no WCAG 2.1 AA violations", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /vulnerabilities on record$/ })).toBeVisible();
    await expect(page.getByRole("button", { name: "Pause motion" })).toHaveCount(0);
    const { violations } = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
      .analyze();
    expect(violations.map(({ id, nodes }) => [id, ...nodes.map(({ target }) => target)])).toEqual(
      [],
    );
  });
});
