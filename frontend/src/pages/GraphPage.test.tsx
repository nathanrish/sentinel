import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { GraphLink, GraphNeighbours } from "../api/client";
import { detail, neighbours, renderApp, stubApi } from "../test/app";

const PAGE = `/graph/vulnerability/${detail.cve_id}`;
const first = neighbours.sections[0]?.links[0] as GraphLink;
const technique = first.node;

const usedBy: GraphNeighbours = {
  known_at: null,
  node: technique,
  sections: [
    {
      type: "group",
      links: [
        {
          ...first,
          relation: "uses",
          direction: "incoming",
          node: { type: "group", key: "G0007", name: "APT28" },
        },
      ],
      total: 48,
      cut: true,
    },
  ],
};
const TECHNIQUE = "/api/v1/graph/technique/T1190";

async function openTable() {
  await userEvent.click(await screen.findByText("Show as a table"));
}

describe("graph explorer", () => {
  it("[G4-02.1] draws each basis of a link with a pattern of its own", async () => {
    const bases = ["observed", "source_claim", "analyst", "inferred"] as const;
    const links = bases.map((classification, index) => ({
      ...first,
      node: { ...technique, key: `T${index}`, name: `Technique ${index}` },
      statements: first.statements.map((statement) => ({ ...statement, classification })),
    }));
    stubApi({
      [`/api/v1${PAGE}`]: { ...neighbours, sections: [{ ...neighbours.sections[0], links }] },
    });
    renderApp(PAGE);
    const lines = await screen.findAllByTestId("edge");
    const patterns = lines.map(
      (line) => `${line.getAttribute("stroke-width")} ${line.getAttribute("stroke-dasharray")}`,
    );
    expect(new Set(patterns).size).toBe(bases.length);
    expect(
      within(screen.getByRole("list", { name: "Lines" }))
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["Observed", "Stated by a source", "Analyst judgement", "Inferred"]);
  });

  it("[G4-02.2] opens the evidence of the selected line", async () => {
    stubApi();
    renderApp(PAGE);
    fireEvent.click(await screen.findByTestId("edge"));
    const selected = within(screen.getByRole("region", { name: "Selected link" }));
    expect(
      selected.getByText("CVE-2026-1001 is exploited with Exploit Public-Facing Application."),
    ).toBeVisible();
    expect(selected.getByText("Attackers send a crafted request.")).toBeVisible();
    expect(selected.getByText(/^Stated by CTID mappings/)).toHaveTextContent(
      "Known to SENTINEL since 25 Dec 2026.",
    );
    expect(selected.getByRole("link", { name: "reports.test" })).toHaveAttribute(
      "href",
      "https://reports.test/one",
    );
  });

  it("[G4-02.3] offers the data and steps of the map in a table", async () => {
    stubApi({ [TECHNIQUE]: usedBy });
    renderApp(PAGE);
    await openTable();
    const row = within(screen.getByRole("row", { name: /^Exploit Public-Facing Application/ }));
    expect(row.getByText("Stated by a source")).toBeVisible();
    await userEvent.click(row.getByText(/is exploited with/, { selector: "summary" }));
    expect(row.getByText("Attackers send a crafted request.")).toBeVisible();
    await userEvent.click(row.getByRole("button", { name: /^Show its links/ }));
    const next = await screen.findByRole("table", { name: `Links of ${technique.name}` });
    expect(within(next).getByRole("rowheader", { name: "APT28" })).toBeVisible();
    expect(screen.getByTestId("address")).toHaveTextContent("open=technique%3AT1190");
    expect(screen.getAllByTestId("edge")).toHaveLength(2);
  });

  it("[G4-02.4] shows how many links are missing from the map and the table", async () => {
    stubApi({ [TECHNIQUE]: usedBy });
    renderApp(`${PAGE}?open=technique:T1190`);
    expect(await screen.findByTestId("missing")).toHaveTextContent("47 more Groups");
    await openTable();
    expect(screen.getByText("47 more Groups are not listed.")).toBeVisible();
  });

  it("closes what was reached only through the closed node", async () => {
    const group = { ...usedBy, node: { type: "group", key: "G0007", name: "APT28" }, sections: [] };
    stubApi({ [TECHNIQUE]: usedBy, "/api/v1/graph/group/G0007": group });
    renderApp(`${PAGE}?open=technique:T1190&open=group:G0007`);
    await screen.findByTestId("missing");
    await openTable();
    await userEvent.click(
      screen.getByRole("button", { name: `Hide its links (${technique.name})` }),
    );
    expect(screen.getByTestId("address")).toHaveTextContent(/1001$/);
  });

  it("says that no source states a link, and not that there is none", async () => {
    stubApi({ [`/api/v1${PAGE}`]: { ...neighbours, sections: [] } });
    renderApp(PAGE);
    expect(await screen.findByText(/That does not mean that no link exists/)).toBeVisible();
  });
});

describe("graph start", () => {
  it("offers exploited CVEs, and finds vendors", async () => {
    stubApi({
      "/api/v1/vendors": { items: [{ id: 7, name: "Acme", cve_count: 3, kev_count: 3 }], total: 1 },
    });
    renderApp("/graph");
    expect(await screen.findByRole("link", { name: /^CVE-2026-1001/ })).toHaveAttribute(
      "href",
      PAGE,
    );
    await userEvent.type(screen.getByRole("searchbox"), "acme");
    expect(await screen.findByRole("link", { name: /^Acme\s*Vendor/ })).toHaveAttribute(
      "href",
      "/graph/vendor/7",
    );
  });
});
