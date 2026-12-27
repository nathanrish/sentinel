import { expect, test } from "@playwright/test";

test("a user follows a group to a technique and its evidence", async ({ page }) => {
  await page.goto("/command-center");
  await page.getByRole("link", { name: "ATT&CK", exact: true }).click();
  await page.getByLabel("Show").selectOption("Groups");
  await page.getByRole("searchbox").fill("fancy bear");
  await page.getByRole("link", { name: "G0007" }).click();
  await expect(page.getByRole("heading", { name: "APT28" })).toBeVisible();

  await page.getByRole("link", { name: "PowerShell", exact: true }).first().click();
  await expect(page.getByText("Technique T1059.001")).toBeVisible();
  await page.getByLabel("With").selectOption("Groups (1)");
  await expect(page.getByText("Stated by MITRE ATT&CK for Enterprise")).toBeVisible();
  await expect(page.getByText("The MITRE Corporation").first()).toBeVisible();
});

test("[G2-04.1] a user goes from an exploited CVE to its technique and back", async ({ page }) => {
  await page.goto("/vulnerabilities/CVE-2024-34102");
  const techniques = page.getByRole("region", { name: "ATT&CK techniques" });
  await techniques.getByRole("link", { name: "Command and Scripting Interpreter" }).click();
  await expect(page.getByText("Technique T1059")).toBeVisible();
  const exploited = page.getByRole("region", { name: "Exploited CVEs" });
  await exploited.getByRole("link", { name: "CVE-2024-34102" }).click();
  await expect(page.getByRole("heading", { name: "CVE-2024-34102" })).toBeVisible();
});

test("[G2-05.2] a user sees which source uses the names of a group", async ({ page }) => {
  await page.goto("/attack/group/G0007");
  const names = page.getByRole("region", { name: "Who uses which name" });
  await names.getByText(/^All names|^Other names/).click();
  await expect(names.getByRole("rowheader", { name: "Pawn Storm" })).toBeVisible();
  await expect(names.getByText("A shared name does not make them the same group.")).toBeVisible();
});
