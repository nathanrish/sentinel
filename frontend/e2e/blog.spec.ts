import { expect, test } from "@playwright/test";

test("[B1-01.4] a visitor follows a claim to its source", async ({ page }) => {
  await page.goto("/sources");
  await page.getByRole("link", { name: "Blog", exact: true }).click();
  await page.getByRole("link", { name: /^Prompt injection/ }).click();
  await page
    .getByRole("link", { name: /^Source 2: / })
    .first()
    .click();
  const source = page.getByTestId("source").nth(1);
  await expect(source).toBeInViewport();
  await expect(source.getByRole("link")).toHaveAttribute("href", /^https:\/\/www\.usenix\.org\//);
});
