import { expect, test } from "@playwright/test";

test("[C4-01.6] a team plays an exercise and shares its course of events", async ({ page }) => {
  await page.goto("/command-center");
  await page.getByRole("link", { name: "Tabletop exercises", exact: true }).click();
  await page.getByRole("link", { name: /^Systems held to ransom/ }).click();
  await expect(page.getByText("This is a scenario, not a forecast.")).toBeVisible();
  const play = page.getByRole("region", { name: "Play it through" });
  await play.getByRole("button", { name: "Show everything" }).click();
  await play.getByRole("button", { name: "Another course of events" }).click();
  await expect(play.getByText("Course of events 2")).toBeVisible();
  await play.getByRole("button", { name: "Show everything" }).click();
  const events = await play.getByTestId("event").allTextContents();

  await page.goto(page.url());
  await play.getByRole("button", { name: "Show everything" }).click();
  await expect(play.getByTestId("event")).toHaveText(events);
});
