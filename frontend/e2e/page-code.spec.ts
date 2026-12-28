import { expect, test } from "@playwright/test";

test("[S7-08.1] a page's code is fetched when the page is opened", async ({ page }) => {
  const scripts: string[] = [];
  page.on("request", (request) => scripts.push(new URL(request.url()).pathname));
  const pages = () =>
    scripts.flatMap((path) => path.match(/\/assets\/(\w+Page)-/)?.[1] ?? []).sort();

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("the few that attackers use");
  expect(pages()).toEqual(["WelcomePage"]);

  await page.getByRole("link", { name: "Read the research blog" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Blog" })).toBeVisible();
  expect(pages()).toContain("BlogPage");
  expect(pages()).not.toContain("OverviewPage");
});

test("[S7-08.4] a page that is being left can't take the visitor back", async ({ page }) => {
  await page.route(/\/assets\/AttackObjectPage-/, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1000));
    await route.continue();
  });
  await page.goto("/attack?kind=group");
  const group = page.getByRole("link", { name: "G0007" });
  await expect(group).toBeVisible();
  // The search is applied shortly after the last key. The click comes first.
  await page.getByRole("searchbox").fill("fancy bear");
  await group.click();
  await expect(page.getByRole("status")).toHaveText("Opening the page");
  await expect(page.getByRole("heading", { name: "APT28" })).toBeVisible();
});
