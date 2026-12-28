import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import type { Certificate } from "../api/client";
import { renderApp, stubApi } from "../test/app";

const PATH = "/api/v1/certificates";
const certificate: Certificate = {
  sha1: "50651a66977ae38a8f2c99440d2d80d11f691eb4",
  listed_at: "2026-12-02T10:33:06Z",
  reason: "Vidar C&C",
  family: "Vidar",
  software: [{ kind: "software", attack_id: "S9050", name: "Vidar" }],
  source_name: "SSL Blacklist, abuse.ch",
  source_url: "https://sslbl.abuse.ch/",
  classification: "source_claim",
  observed_at: "2026-12-27T15:40:00Z",
};
const pageOf = (...items: Certificate[]) => ({ items, total: items.length, limit: 25, offset: 0 });

test("[G6-01.2] an indicator is defanged and cannot be clicked", async () => {
  const hostile = { ...certificate, reason: "https://evil.test/a", software: [] };
  stubApi({ [PATH]: pageOf(hostile) });
  await renderApp("/certificates");
  const cell = await screen.findByText("hxxps[://]evil[.]test/a");
  expect(document.body).not.toHaveTextContent("evil.test");
  expect(screen.getByText(certificate.sha1)).toBeVisible();
  const row = cell.closest("tr");
  expect(row).not.toBeNull();
  expect(within(row as HTMLElement).queryByRole("link")).not.toBeInTheDocument();
});

test("[G6-01.7] software with the same name is linked", async () => {
  stubApi({ [PATH]: pageOf(certificate) });
  await renderApp("/certificates");
  const link = await screen.findByRole("link", { name: "Vidar" });
  expect(link).toHaveAttribute("href", "/attack/software/S9050");
});

test("[G6-01.6] a fingerprint that is not listed is not called safe", async () => {
  const requests = stubApi({
    [PATH]: (url: URL) => (url.searchParams.has("search") ? pageOf() : pageOf(certificate)),
  });
  await renderApp("/certificates");
  await screen.findByText(certificate.sha1);
  await userEvent.type(screen.getByRole("searchbox"), "ff:ff:ff:ff");
  expect(await screen.findByText("Not in the list")).toBeVisible();
  expect(screen.getByText(/does not mean that it is safe/)).toBeVisible();
  expect(requests.at(-1)?.searchParams.get("search")).toBe("ff:ff:ff:ff");
});
