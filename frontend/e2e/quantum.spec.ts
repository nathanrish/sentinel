import { expect, test } from "@playwright/test";

test("[Q3-01.5] a user checks the names of algorithms and shares the result", async ({ page }) => {
  await page.goto("/quantum");
  await page
    .getByRole("textbox", { name: "Names of algorithms or cipher suites" })
    .fill("sha256WithRSAEncryption\nTLS_AES_128_GCM_SHA256");
  await page.getByRole("button", { name: "Check names" }).click();
  const cards = page.getByRole("list", { name: "Algorithms" }).getByRole("listitem");
  await expect(cards).toHaveCount(2);
  await expect(cards.first()).toContainText("Quantum-vulnerable");
  await page.reload();
  await expect(cards.last()).toContainText("TLS_AES_128_GCM_SHA256");
});
