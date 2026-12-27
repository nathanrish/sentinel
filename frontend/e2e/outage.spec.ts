import { expect, test } from "@playwright/test";

const PAGES = [
  ["/command-center", "Command center", "CVE-2026-156442"],
  ["/vulnerabilities", "Vulnerabilities", "CVE-2026-156442"],
  ["/vulnerabilities/CVE-2026-156442", "CVE-2026-156442", "Confirmed by CISA"],
  ["/attack", "ATT&CK", "Command and Scripting Interpreter"],
  ["/attack/group/G0007", "APT28", "G0007"],
  ["/forecast", "KEV forecast", "80%"],
] as const;

for (const [address, title, content] of PAGES) {
  test(`[S6-01.1] ${address} works and says that its data is old while every source is down`, async ({
    page,
  }) => {
    const failures: string[] = [];
    page.on("response", (response) => {
      if (response.status() >= 400) {
        failures.push(`${response.status()} ${response.url()}`);
      }
    });
    await page.goto(address);
    await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
    const notice = page.getByRole("status").filter({ hasText: "Data notice" });
    await expect(notice).toContainText("CISA Known Exploited Vulnerabilities is out of date.");
    await expect(page.getByText(content).first()).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(failures).toEqual([]);
  });
}

test("[S6-01.1] the sources page names each source that is down", async ({ page }) => {
  await page.goto("/sources");
  await expect(page.getByText("The source answered HTTP 503.")).toHaveCount(8);
});
