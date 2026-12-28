import AxeBuilder from "@axe-core/playwright";
import { expect, type Locator, type Page, test } from "@playwright/test";

const PAGES = [
  ["/command-center", "Command center"],
  ["/vulnerabilities", "Vulnerabilities"],
  ["/vulnerabilities/CVE-2026-156442", "CVE-2026-156442"],
  ["/vulnerabilities/CVE-2026-35458", "CVE-2026-35458"],
  ["/vulnerabilities/CVE-2024-34102", "CVE-2024-34102"],
  ["/attack", "ATT&CK"],
  ["/attack/technique/T1059", "Command and Scripting Interpreter"],
  ["/attack/group/G0007", "APT28"],
  ["/graph", "Graph"],
  ["/graph/vulnerability/CVE-2024-34102?open=technique:T1059", "CVE-2024-34102"],
  ["/certificates", "Certificates"],
  ["/forecast", "KEV forecast"],
  ["/scenarios", "Defence scenarios"],
  ["/exercises", "Tabletop exercises"],
  ["/quantum", "Quantum readiness"],
  ["/quantum/inventories", "Migration plan"],
  ["/models", "Forecasting models"],
  ["/lab", "Research lab"],
  ["/replay", "Look back"],
  ["/reading-list", "Reading list"],
  ["/blog", "Blog"],
  ["/blog/how-large-a-quantum-computer-breaks-rsa", "How large a quantum computer"],
  ["/sources", "Sources"],
] as const;

async function findViolations(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
    .analyze();
  return violations.map(({ id, nodes }) => [id, ...nodes.map(({ target }) => target.join(" "))]);
}

test("[S7-02.6] a user selects a vendor and opens one of its CVEs", async ({ page }) => {
  await page.goto("/command-center");
  await expect(page.getByRole("heading", { name: "Command center" })).toBeVisible();
  await page.getByRole("button", { name: /^Microsoft/ }).click();
  await expect(page).toHaveURL(/vendor=Microsoft/);
  // The address changes a moment before the page does.
  await expect(page.getByRole("button", { name: "Remove the filter Microsoft" })).toBeVisible();
  const newest = page.getByRole("region", { name: "Newest in KEV" });
  const link = newest.getByRole("link", { name: /^CVE-/ }).first();
  const id = await link.innerText();
  await link.click();
  await expect(page.getByRole("heading", { name: id })).toBeVisible();
  await expect(page.getByText("Confirmed by CISA")).toBeVisible();
});

for (const [address, title] of PAGES) {
  test(`[S6-05.1] ${address} has no WCAG 2.1 AA violations`, async ({ page }) => {
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(await findViolations(page)).toEqual([]);
  });
}

test("[S6-05.1] the search has no WCAG 2.1 AA violations", async ({ page }) => {
  await page.goto("/sources");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.keyboard.press("Control+k");
  await page.keyboard.type("gotenberg");
  await expect(page.getByRole("option", { name: /^CVE-/ }).first()).toBeVisible();
  expect(await findViolations(page)).toEqual([]);
});

test("[S6-05.2] a user searches and opens evidence by keyboard alone", async ({ page }) => {
  /** Press Tab until this element has the focus, which has to be visible at every stop. */
  async function tabTo(target: Locator) {
    await expect(target).toBeVisible();
    for (let presses = 0; presses < 60; presses++) {
      await page.keyboard.press("Tab");
      // Names the element, so that a failure says which stop has no outline.
      const hidden = await page.evaluate(() => {
        const element = document.activeElement ?? document.body;
        return getComputedStyle(element).outlineStyle === "none" ? element.outerHTML : null;
      });
      expect(hidden).toBeNull();
      if (await target.evaluate((element) => element === document.activeElement)) {
        return;
      }
    }
    throw new Error("The element cannot be reached by keyboard.");
  }

  await page.goto("/command-center");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.keyboard.press("Control+k");
  await expect(page.getByRole("combobox")).toBeFocused();
  await page.keyboard.type("vulnerabilities");
  await expect(
    page.getByRole("option", { name: /^Vulnerabilities/, selected: true }),
  ).toBeVisible();
  await page.keyboard.press("Enter");

  await tabTo(page.getByRole("searchbox"));
  await page.keyboard.type("catdv");
  await expect(page.getByText("1 to 2 of 2, newest first")).toBeVisible();
  await tabTo(page.getByRole("link", { name: "CVE-2026-156442" }));
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "CVE-2026-156442" })).toBeVisible();
  await tabTo(page.getByRole("link", { name: "CISA Known Exploited Vulnerabilities" }));
});
