import { expect, test } from "@playwright/test";

test("[G4-02.2] a user goes from a CVE to a technique and reads the evidence", async ({ page }) => {
  await page.goto("/vulnerabilities/CVE-2024-34102");
  await page.getByRole("link", { name: "Explore its links in the graph" }).click();
  const node = page.getByTestId("node").filter({ hasText: "Command and Scripting" });
  await node.locator("circle").last().click();
  const selected = page.getByRole("region", { name: "Selected link" });
  await expect(selected.getByText("Stated by Mappings Explorer")).toBeVisible();
  await selected.getByRole("button", { name: /^Show its links/ }).click();
  await expect(page.getByTestId("node").filter({ hasText: "Antivirus" })).toBeVisible();
});

test("[G4-02.3] a user takes the same steps by keyboard alone", async ({ page }) => {
  await page.goto("/graph/vulnerability/CVE-2024-34102");
  await page.getByText("Show as a table").focus();
  await page.keyboard.press("Enter");
  const show = page.getByRole("button", {
    name: "Show its links (Command and Scripting Interpreter)",
  });
  await show.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("table", { name: "Links of Command and Scripting Interpreter" }),
  ).toBeVisible();
});

test("[G3-01.5] a user asks for a day before the collection and comes back", async ({ page }) => {
  await page.goto("/graph/vulnerability/CVE-2024-34102");
  await page.getByLabel("As known at the end of (UTC)").fill("2020-01-01");
  await page.getByRole("button", { name: "Show that day" }).click();
  await expect(page.getByText("It had not collected any link for this by then.")).toBeVisible();
  await page.getByRole("button", { name: "Back to now" }).click();
  await expect(page.getByTestId("node").first()).toBeVisible();
});
