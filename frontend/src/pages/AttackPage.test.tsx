import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import {
  attackPage,
  attackRelation,
  attackRelease,
  claim,
  detail,
  failure,
  renderApp,
  stubApi,
  technique,
} from "../test/app";

const PAGE = "/attack/technique/T1059.001";
const OBJECT = `/api/v1/attack/objects/technique/T1059.001`;

describe("ATT&CK", () => {
  it.each(["/attack", PAGE])("[S5-01.3] shows version and copyright on %s", async (address) => {
    stubApi();
    await renderApp(address);
    expect(await screen.findByText(/^ATT&CK for Enterprise 20\.2, released/)).toBeVisible();
    expect(
      screen.getByText(
        /© 2026 The MITRE Corporation\. This work is reproduced and distributed with the permission/,
      ),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Terms of use" })).toBeVisible();
  });

  it("filters by kind, text and retired entries, and keeps the filters in the address", async () => {
    const requests = stubApi();
    await renderApp("/attack");
    await userEvent.selectOptions(screen.getByLabelText("Show"), "Groups");
    await userEvent.click(screen.getByLabelText("Include retired"));
    await userEvent.type(screen.getByRole("searchbox"), "apt");
    await expect
      .poll(() => screen.getByTestId("address").textContent)
      .toBe("/attack?kind=group&retired=include&search=apt");
    await expect
      .poll(() => requests.at(-1)?.search)
      .toBe("?kind=group&search=apt&include_retired=true&limit=25&offset=0");
  });

  it("[S5-01.2] keeps the chosen release while the reader follows links", async () => {
    const requests = stubApi();
    await renderApp("/attack");
    await screen.findByRole("option", { name: "20.1" });
    await userEvent.selectOptions(screen.getByLabelText("Release"), "20.1");
    await userEvent.click(await screen.findByRole("link", { name: "T1059.001" }));
    expect(await screen.findByRole("heading", { name: "PowerShell" })).toBeVisible();
    expect(requests.filter((url) => url.pathname === OBJECT).at(-1)?.search).toBe("?version=20.1");
    expect(screen.getByRole("link", { name: "Execution" })).toHaveAttribute(
      "href",
      "/attack/tactic/TA0002?version=20.1",
    );
  });

  it("[S7-03.2] shows techniques under their tactics, with counts and links", async () => {
    stubApi();
    await renderApp("/attack");
    const matrix = within(await screen.findByRole("region", { name: "Matrix" }));
    expect(
      (await matrix.findAllByRole("heading", { level: 3 })).map((item) => item.textContent),
    ).toEqual(["Initial Access1 technique", "Execution2 techniques"]);
    const execution = within(matrix.getByRole("region", { name: "Execution" }));
    expect(execution.getByRole("link", { name: /^Scripting.*126$/ })).toHaveAttribute(
      "href",
      "/attack/technique/T1059",
    );
    expect(execution.queryByRole("link", { name: /Phishing/ })).toBeNull();
  });

  it("marks retired entries", async () => {
    const item = attackPage.items[0];
    stubApi({
      "/api/v1/attack/objects": { ...attackPage, items: [{ ...item, revoked: true }] },
      [OBJECT]: { ...technique, revoked: true, replaced_by: technique.parent },
    });
    await renderApp("/attack");
    expect(await screen.findByText("Revoked")).toBeVisible();
    await userEvent.click(screen.getByRole("link", { name: "T1059.001" }));
    expect(await screen.findByText(/MITRE revoked this entry\. It was replaced by/)).toBeVisible();
  });

  it("says when nothing was collected", async () => {
    stubApi({ "/api/v1/attack/objects": { ...attackPage, release: null, items: [], total: 0 } });
    await renderApp("/attack");
    expect(await screen.findByText("ATT&CK has not been collected yet")).toBeVisible();
  });
});

describe("ATT&CK entry", () => {
  it("[S5-02.1] shows who states a relationship and the evidence", async () => {
    const requests = stubApi();
    await renderApp(PAGE);
    const list = await screen.findByRole("list", { name: "Relationships" });
    const claim = within(list).getByRole("listitem");
    expect(claim).toHaveTextContent("APT28 uses PowerShell");
    expect(claim).toHaveTextContent("Stated by MITRE ATT&CK for Enterprise. Evidence: Report A");
    expect(within(claim).getByRole("link", { name: "Report A" })).toHaveAttribute(
      "href",
      "https://example.test/report-a",
    );
    await userEvent.selectOptions(screen.getByLabelText("With"), "Mitigations (1)");
    expect(requests.at(-1)?.searchParams.get("related")).toBe("mitigation");
  });

  it("[S7-03.3] draws the listed relationships and says when more exist", async () => {
    const others = ["APT28", "APT29", "FIN7"].map((name, index) => ({
      ...attackRelation,
      other: { kind: "group" as const, attack_id: `G000${index}`, name },
    }));
    stubApi({
      [OBJECT]: { ...technique, related: [{ kind: "group", count: 60 }] },
      [`${OBJECT}/relationships`]: others,
    });
    await renderApp(PAGE);
    const map = within(await screen.findByRole("list", { name: "Map" }));
    expect(map.getAllByRole("link").map((link) => link.textContent)).toEqual([
      "APT28",
      "APT29",
      "FIN7",
    ]);
    const list = within(screen.getByRole("list", { name: "Relationships" }));
    expect(list.getAllByRole("listitem")).toHaveLength(3);
    expect(screen.getByText(/Map of the 3 relationships listed below, of 60 in all/)).toBeVisible();
  });

  it("[S5-02.2] claims no relationship when no source states one", async () => {
    stubApi({ [OBJECT]: { ...technique, related: [] } });
    await renderApp(PAGE);
    expect(
      await screen.findByText("No source states a relationship for this entry."),
    ).toBeVisible();
  });

  it("turns MITRE's markup into links and code, without the citation marks", async () => {
    stubApi({ [OBJECT]: { ...technique, related: [] } });
    await renderApp(PAGE);
    expect(await screen.findByText("powershell.exe")).toHaveProperty("tagName", "CODE");
    expect(screen.getByRole("link", { name: "APT28" })).toHaveAttribute(
      "href",
      "/attack/group/G0007",
    );
    expect(screen.queryByText(/Citation/)).toBeNull();
  });

  it("explains an entry that a release does not have", async () => {
    stubApi({
      [OBJECT]: failure(404, "SENTINEL has no ATT&CK technique T1059.001 in this release."),
    });
    await renderApp(`${PAGE}?version=${attackRelease.version}`);
    expect(await screen.findByRole("alert")).toHaveTextContent("in this release");
    expect(screen.getByLabelText("Release")).toBeVisible();
  });

  it("shows a not-found page for an unknown kind", async () => {
    stubApi();
    await renderApp("/attack/person/T1059");
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeVisible();
  });

  it("[G2-04.3] lists the exploited CVEs that a source links to the technique", async () => {
    const requests = stubApi({
      [`${OBJECT}/vulnerabilities`]: {
        items: [claim, { ...claim, cve_id: "CVE-2026-1002", technique_id: "T1086" }],
        total: 30,
        limit: 25,
        offset: 0,
      },
    });
    await renderApp(PAGE);
    const region = within(await screen.findByRole("region", { name: "Exploited CVEs" }));
    expect(await region.findByRole("link", { name: detail.cve_id })).toHaveAttribute(
      "href",
      `/vulnerabilities/${detail.cve_id}`,
    );
    expect(region.getByText("30 links to exploited CVEs, newest CVE first.")).toBeVisible();
    expect(region.getByText(/The source names T1086, which this technique replaced/)).toBeVisible();
    await userEvent.click(region.getByRole("button", { name: "Next" }));
    await expect
      .poll(
        () => requests.filter((url) => url.pathname.endsWith("/vulnerabilities")).at(-1)?.search,
      )
      .toBe("?limit=25&offset=25");
  });

  it("says that no source links an exploited CVE to the technique", async () => {
    stubApi({ [`${OBJECT}/vulnerabilities`]: { items: [], total: 0, limit: 25, offset: 0 } });
    await renderApp(PAGE);
    expect(
      await screen.findByText(/No source that SENTINEL collects links an exploited CVE/),
    ).toBeVisible();
  });

  const MITRE = "MITRE ATT&CK for Enterprise";
  const MISP = "MISP galaxy";
  const andariel = {
    ...technique,
    kind: "group",
    attack_id: "G0138",
    name: "Andariel",
    aliases: ["Silent Chollima", "Onyx Sleet"],
  };
  const byMitre = { source_name: MITRE, holder: "Andariel", attack_id: "G0138" };
  const record = {
    source_name: MISP,
    source_url: "https://misp.test",
    classification: "source_claim",
    name: "Lazarus Group",
    aliases: ["Andariel", "Hidden Cobra", "HIDDEN COBRA"],
    shared_names: ["Andariel"],
    groups: [
      { kind: "group", attack_id: "G0032", name: "Lazarus Group" },
      { kind: "group", attack_id: "G0138", name: "Andariel" },
    ],
    report_urls: ["https://reports.test/lazarus", "javascript:alert(1)"],
    observed_at: "2026-12-25T09:40:00Z",
  };
  const GROUP = "/api/v1/attack/objects/group/G0138";
  const groupApi = (names: unknown[], records: unknown[]) => ({
    [GROUP]: andariel,
    [`${GROUP}/relationships`]: [],
    [`${GROUP}/names`]: { names, records },
  });

  it("[G2-05.1] marks a name that sources use for different groups, with each use", async () => {
    stubApi(
      groupApi(
        [
          {
            name: "Andariel",
            claims: [byMitre, { source_name: MISP, holder: "Lazarus Group", attack_id: null }],
          },
          {
            name: "Onyx Sleet",
            claims: [byMitre, { source_name: MITRE, holder: "Kimsuky", attack_id: "G0094" }],
          },
          {
            name: "Silent Chollima",
            claims: [byMitre, { source_name: MISP, holder: "SILENT CHOLLIMA", attack_id: null }],
          },
        ],
        [record],
      ),
    );
    await renderApp("/attack/group/G0138");
    const table = within(
      await screen.findByRole("table", { name: "Names that sources use differently" }),
    );
    expect(table.getAllByRole("rowheader").map((cell) => cell.textContent)).toEqual([
      "Andariel",
      "Onyx Sleet",
    ]);
    expect(
      within(table.getByRole("row", { name: /^Andariel/ }))
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual([`Andariel by ${MITRE}`, `Lazarus Group by ${MISP}`]);
    expect(table.getByRole("link", { name: "Kimsuky" })).toHaveAttribute(
      "href",
      "/attack/group/G0094",
    );
    await userEvent.click(screen.getByText("Other names (1)"));
    expect(
      within(screen.getByRole("table", { name: "Names used for this group" })).getByRole(
        "rowheader",
      ),
    ).toHaveTextContent("Silent Chollima");
  });

  it("[G2-05.2] does not call an entry that shares a name the same group", async () => {
    stubApi(groupApi([{ name: "Andariel", claims: [byMitre] }], [record]));
    await renderApp("/attack/group/G0138");
    const entries = within(await screen.findByRole("list", { name: "Entries that share a name" }));
    expect(screen.getByText("A shared name does not make them the same group.")).toBeVisible();
    const entry = within(entries.getAllByRole("listitem")[0] as HTMLElement);
    expect(entry.getByText("Shared name: Andariel")).toBeVisible();
    expect(entry.getByText("Its other names: Hidden Cobra")).toBeVisible();
    expect(entry.getByRole("link", { name: "Lazarus Group" })).toHaveAttribute(
      "href",
      "/attack/group/G0032",
    );
    expect(entry.queryByRole("link", { name: "Andariel" })).not.toBeInTheDocument();
    await userEvent.click(entry.getByText("2 reports"));
    expect(entry.getByRole("link", { name: "reports.test" })).toBeVisible();
    expect(entry.queryByRole("link", { name: /javascript/ })).not.toBeInTheDocument();
  });

  it("[G2-05.1] says when no source uses a name differently", async () => {
    stubApi(groupApi([{ name: "Andariel", claims: [byMitre] }], []));
    await renderApp("/attack/group/G0138");
    expect(await screen.findByText(/uses one of these names for more than one/)).toBeVisible();
    expect(
      screen.queryByText("Entries of other sources that share a name"),
    ).not.toBeInTheDocument();
  });
});
