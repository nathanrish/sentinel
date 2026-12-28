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
