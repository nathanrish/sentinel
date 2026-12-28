import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { detail, page, renderApp, source, stubApi } from "../test/app";

const address = () => screen.getByTestId("address").textContent;

describe("vulnerability list", () => {
  it("[S1-07.1] shows the facts of each entry", async () => {
    stubApi();
    await renderApp("/vulnerabilities");
    const row = (await screen.findByText("Acme Gateway flaw")).closest("tr") as HTMLElement;
    for (const text of [
      "CVE-2026-1001",
      "Acme",
      "Gateway",
      "20 Dec 2026",
      "Known",
      "CVSS 4.0 by acme",
    ]) {
      expect(within(row).getByText(text)).toBeVisible();
    }
  });

  it("[S1-07.2] keeps filters in the address and starts again at the first page", async () => {
    const requests = stubApi();
    await renderApp("/vulnerabilities?page=2");
    await screen.findByText("Acme Gateway flaw");
    await userEvent.type(screen.getByRole("searchbox"), "acme");
    await userEvent.click(screen.getByRole("checkbox", { name: "Known ransomware use" }));
    await waitFor(() => {
      expect(address()).toContain("search=acme");
      expect(address()).toContain("ransomware=known");
      expect(address()).not.toContain("page=");
      expect(requests.at(-1)?.search).toBe("?search=acme&ransomware_only=true&limit=25&offset=0");
    });
  });

  it("[S1-07.2] restores a view from its address", async () => {
    const requests = stubApi();
    await renderApp("/vulnerabilities?search=acme&from=2026-12-01&removed=include&page=2");
    await screen.findByText("Acme Gateway flaw");
    expect(screen.getByRole("searchbox")).toHaveValue("acme");
    expect(screen.getByLabelText("Added from")).toHaveValue("2026-12-01");
    expect(screen.getByRole("checkbox", { name: "Include removed" })).toBeChecked();
    const query = requests.find((url) => url.pathname === "/api/v1/vulnerabilities")?.searchParams;
    expect(Object.fromEntries(query ?? [])).toEqual({
      search: "acme",
      added_from: "2026-12-01",
      include_removed: "true",
      limit: "25",
      offset: "25",
    });
  });

  it("[S1-07.3] offers to clear filters when nothing matches", async () => {
    stubApi({
      "/api/v1/vulnerabilities": (url: URL) =>
        url.searchParams.has("search") ? { ...page, items: [], total: 0 } : page,
    });
    await renderApp("/vulnerabilities?search=nothing");
    await userEvent.click(await screen.findByRole("button", { name: "Clear filters" }));
    expect(await screen.findByText("Acme Gateway flaw")).toBeVisible();
    expect(screen.getByRole("searchbox")).toHaveValue("");
    expect(address()).toBe("/vulnerabilities");
  });

  it("[S1-07.4] shows HTML from a source as plain text", async () => {
    const name = '<img src="x" onerror="alert(1)"> flaw';
    stubApi({ "/api/v1/vulnerabilities": { ...page, items: [{ ...detail, name }] } });
    const { container } = await renderApp("/vulnerabilities");
    expect(await screen.findByText(name)).toBeVisible();
    expect(container.querySelector("img")).toBeNull();
  });

  it("[S1-07.5] says when ransomware use is unknown", async () => {
    const kev = { ...detail.kev, ransomware_use: "unknown" };
    stubApi({ "/api/v1/vulnerabilities": { ...page, items: [{ ...detail, kev }] } });
    await renderApp("/vulnerabilities");
    const row = (await screen.findByText("Acme Gateway flaw")).closest("tr") as HTMLElement;
    expect(within(row).getByText("Unknown")).toBeVisible();
  });

  it.each([
    [[{ ...source, freshness: "stale" }], "is out of date"],
    [[{ ...source, last_failure: {} }], "The last collection of CISA KEV failed"],
    [[{ ...source, freshness: "never_collected", last_success_at: null }], "never been collected"],
    [[], "No source has been collected yet"],
  ])("[S1-07.7] warns about source problems, case %#", async (sources, message) => {
    stubApi({ "/api/v1/sources": sources });
    await renderApp("/vulnerabilities");
    expect(await screen.findByText(new RegExp(message))).toBeVisible();
  });

  it("[S1-07.7] shows no notice when sources are healthy", async () => {
    stubApi();
    await renderApp("/vulnerabilities");
    await screen.findByText("Acme Gateway flaw");
    expect(screen.queryByText("Data notice:")).toBeNull();
  });

  it("lists every CVE, also those outside KEV", async () => {
    const other = { ...page.items[0], cve_id: "CVE-2026-2002", name: "Quiet flaw" };
    const requests = stubApi({
      "/api/v1/vulnerabilities": (url: URL) =>
        url.searchParams.get("scope") === "all"
          ? { ...page, items: [{ ...other, kev: null, score: null, products: "" }] }
          : page,
    });
    await renderApp("/vulnerabilities?search=acme&from=2026-12-01&ransomware=known&severity=high");
    await screen.findByText("Acme Gateway flaw");
    await userEvent.selectOptions(screen.getByLabelText("Show"), "All CVEs");
    const row = (await screen.findByText("Quiet flaw")).closest("tr") as HTMLElement;
    for (const text of ["Not listed", "Not scored", "Unknown", "18 Dec 2026"]) {
      expect(within(row).getByText(text)).toBeVisible();
    }
    expect(address()).toBe("/vulnerabilities?scope=all&search=acme&severity=high");
    expect(requests.at(-1)?.search).toBe("?search=acme&severity=high&scope=all&limit=25&offset=0");
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("filters by weakness when the ID is complete", async () => {
    const requests = stubApi();
    await renderApp("/vulnerabilities");
    await screen.findByText("Acme Gateway flaw");
    await userEvent.type(screen.getByLabelText("Weakness"), "79{Enter}");
    await waitFor(() => expect(requests.at(-1)?.searchParams.get("cwe")).toBe("CWE-79"));
    expect(screen.getByLabelText("Weakness")).toHaveValue("CWE-79");
    await userEvent.clear(screen.getByLabelText("Weakness"));
    await userEvent.type(screen.getByLabelText("Weakness"), "injection{Enter}");
    expect(address()).toBe("/vulnerabilities?cwe=CWE-79");
  });
});
