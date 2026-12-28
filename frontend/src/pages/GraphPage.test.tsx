import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { GraphLink, GraphNeighbours, GraphReview } from "../api/client";
import { detail, failure, neighbours, renderApp, stubApi } from "../test/app";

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
    await renderApp(PAGE);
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
    await renderApp(PAGE);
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
    await renderApp(PAGE);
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
    await renderApp(`${PAGE}?open=technique:T1190`);
    expect(await screen.findByTestId("missing")).toHaveTextContent("47 more Groups");
    await openTable();
    expect(screen.getByText("47 more Groups are not listed.")).toBeVisible();
  });

  it("closes what was reached only through the closed node", async () => {
    const group = { ...usedBy, node: { type: "group", key: "G0007", name: "APT28" }, sections: [] };
    stubApi({ [TECHNIQUE]: usedBy, "/api/v1/graph/group/G0007": group });
    await renderApp(`${PAGE}?open=technique:T1190&open=group:G0007`);
    await screen.findByTestId("missing");
    await openTable();
    await userEvent.click(
      screen.getByRole("button", { name: `Hide its links (${technique.name})` }),
    );
    expect(screen.getByTestId("address")).toHaveTextContent(/1001$/);
  });

  it("says that no source states a link, and not that there is none", async () => {
    stubApi({ [`/api/v1${PAGE}`]: { ...neighbours, sections: [] } });
    await renderApp(PAGE);
    expect(await screen.findByText(/That does not mean that no link exists/)).toBeVisible();
  });
});

const dispute: GraphReview = {
  verdict: "disputed",
  reason: "The report names another flaw.",
  author: "Asha",
  at: "2026-12-26T10:00:00Z",
};
const judged = (...reviews: GraphReview[]): GraphNeighbours => ({
  ...neighbours,
  sections: [{ type: "technique", links: [{ ...first, reviews }], total: 1, cut: false }],
});
const signedIn = (role: string) => ({ member: { name: "Asha", role }, sign_in: true });

describe("verdicts", () => {
  it("[G5-01.2] marks a disputed link on the map and in the table", async () => {
    stubApi({ [`/api/v1${PAGE}`]: judged(dispute) });
    await renderApp(PAGE);
    expect(await screen.findByTestId("disputed")).toBeInTheDocument();
    expect(
      within(screen.getByRole("list", { name: "Lines" })).getByText("Disputed by an analyst"),
    ).toBeVisible();
    await openTable();
    const row = within(screen.getByRole("row", { name: /^Exploit Public-Facing Application/ }));
    expect(row.getByText("Disputed by an analyst")).toBeVisible();
    fireEvent.click(screen.getByTestId("edge"));
    const selected = within(screen.getByRole("region", { name: "Selected link" }));
    expect(selected.getByText("The report names another flaw.")).toBeVisible();
    expect(selected.getByRole("list", { name: "Verdicts" })).toHaveTextContent(
      "Disputed by Asha on 26 Dec 2026.",
    );
    expect(selected.getByText("Attackers send a crafted request.")).toBeVisible();
  });

  it("[G5-01.2] does not mark a link that analysts only support", async () => {
    stubApi({ [`/api/v1${PAGE}`]: judged({ ...dispute, verdict: "supported" }) });
    await renderApp(PAGE);
    await screen.findByTestId("edge");
    expect(screen.queryByTestId("disputed")).not.toBeInTheDocument();
  });

  it("[G5-01.5] saves an analyst's verdict and lets them withdraw it", async () => {
    const sent: unknown[] = [];
    let current = judged();
    stubApi({
      "/api/v1/session": signedIn("analyst"),
      [`/api/v1${PAGE}`]: () => current,
      "/api/v1/graph/reviews": async (_: URL, request: Request) => {
        const review = await request.json();
        sent.push(review);
        current = review.verdict === "withdrawn" ? judged() : judged(dispute);
        return { status: 201, body: dispute };
      },
    });
    await renderApp(PAGE);
    fireEvent.click(await screen.findByTestId("edge"));
    const selected = within(screen.getByRole("region", { name: "Selected link" }));
    await userEvent.click(selected.getByRole("button", { name: "Give your verdict" }));
    expect(selected.queryByRole("radio", { name: "Withdraw my verdict" })).not.toBeInTheDocument();
    await userEvent.click(selected.getByRole("radio", { name: "The link does not hold" }));
    await userEvent.type(selected.getByRole("textbox", { name: "Reason" }), dispute.reason);
    await userEvent.click(selected.getByRole("button", { name: "Save verdict" }));
    expect(await selected.findByText("Your verdict is saved.")).toBeVisible();
    expect(screen.getByTestId("disputed")).toBeInTheDocument();
    expect(sent).toEqual([
      {
        start: { type: "vulnerability", key: detail.cve_id },
        relation: "exploitation_technique",
        end: { type: "technique", key: "T1190" },
        verdict: "disputed",
        reason: dispute.reason,
      },
    ]);

    await userEvent.click(selected.getByRole("button", { name: "Give your verdict" }));
    await userEvent.click(selected.getByRole("radio", { name: "Withdraw my verdict" }));
    await userEvent.type(selected.getByRole("textbox", { name: "Reason" }), "I was wrong.");
    await userEvent.click(selected.getByRole("button", { name: "Save verdict" }));
    await waitFor(() => expect(screen.queryByTestId("disputed")).not.toBeInTheDocument());
  });

  it("[G5-01.5] sends the true ends of a link that was reached from its end", async () => {
    let sent: unknown;
    stubApi({
      "/api/v1/session": signedIn("administrator"),
      [TECHNIQUE]: usedBy,
      "/api/v1/graph/reviews": async (_: URL, request: Request) => {
        sent = await request.json();
        return failure(404, "No source states this link now.");
      },
    });
    await renderApp("/graph/technique/T1190");
    fireEvent.click(await screen.findByTestId("edge"));
    const selected = within(screen.getByRole("region", { name: "Selected link" }));
    await userEvent.click(selected.getByRole("button", { name: "Give your verdict" }));
    await userEvent.click(selected.getByRole("radio", { name: "The link holds" }));
    await userEvent.type(selected.getByRole("textbox", { name: "Reason" }), "Seen.");
    await userEvent.click(selected.getByRole("button", { name: "Save verdict" }));
    expect(await selected.findByRole("alert")).toHaveTextContent(
      "Your verdict is not saved: No source states this link now.",
    );
    expect(selected.getByRole("textbox", { name: "Reason" })).toHaveValue("Seen.");
    expect(sent).toMatchObject({ start: { key: "G0007" }, end: { key: "T1190" } });
  });

  it.each([
    ["a visitor", { member: null, sign_in: true }, null],
    ["a viewer", signedIn("viewer"), null],
    ["a past date", signedIn("analyst"), "2026-12-26T23:59:59Z"],
  ])("[G5-01.6] shows verdicts but takes none for %s", async (_, session, known_at) => {
    stubApi({
      "/api/v1/session": session,
      [`/api/v1${PAGE}`]: { ...judged(dispute), known_at },
    });
    await renderApp(PAGE);
    fireEvent.click(await screen.findByTestId("edge"));
    await screen.findByText(session.member ? "Asha" : "Sign in with Google");
    expect(screen.getAllByText("The report names another flaw.")[0]).toBeVisible();
    expect(screen.queryByRole("button", { name: "Give your verdict" })).not.toBeInTheDocument();
  });
});

describe("graph on a past date", () => {
  it("[G3-01.4] shows the chosen day and keeps it in each step", async () => {
    const past = (url: URL) => ({
      ...neighbours,
      known_at: url.searchParams.has("on") ? "2026-12-25T23:59:59.999999Z" : null,
    });
    const requests = stubApi({ [`/api/v1${PAGE}`]: past, [TECHNIQUE]: usedBy });
    await renderApp(PAGE);
    const day = await screen.findByLabelText("As known at the end of (UTC)");
    fireEvent.change(day, { target: { value: "2026-12-25" } });
    await userEvent.click(screen.getByRole("button", { name: "Show that day" }));
    expect(
      await screen.findByText(/^This is what SENTINEL knew at the end of 25 Dec 2026\./),
    ).toBeVisible();
    fireEvent.click(screen.getByTestId("edge"));
    const selected = within(screen.getByRole("region", { name: "Selected link" }));
    expect(selected.getByRole("link", { name: /^Start here/ })).toHaveAttribute(
      "href",
      "/graph/technique/T1190?on=2026-12-25",
    );
    await userEvent.click(selected.getByRole("button", { name: /^Show its links/ }));
    await screen.findByTestId("missing");
    const step = requests.find(({ pathname }) => pathname === TECHNIQUE);
    expect(step?.searchParams.get("on")).toBe("2026-12-25");

    await userEvent.click(screen.getByRole("button", { name: "Back to now" }));
    await waitFor(() => expect(screen.queryByText(/SENTINEL knew at/)).not.toBeInTheDocument());
    expect(screen.getByTestId("address")).toHaveTextContent(`${PAGE}?open=technique%3AT1190`);
  });

  it("[G3-01.5] says that the start was not known yet, and offers another day", async () => {
    stubApi({ [`/api/v1${PAGE}`]: failure(404, "SENTINEL has no vulnerability.") });
    await renderApp(`${PAGE}?on=2026-01-01`);
    expect(
      await screen.findByText(/At the end of 1 Jan 2026, SENTINEL did not know CVE-2026-1001/),
    ).toBeVisible();
    expect(screen.getByLabelText("As known at the end of (UTC)")).toHaveValue("2026-01-01");
  });

  it("[G3-01.5] says that no link was known yet", async () => {
    const known_at = "2020-01-01T23:59:59Z";
    stubApi({ [`/api/v1${PAGE}`]: { ...neighbours, known_at, sections: [] } });
    await renderApp(`${PAGE}?on=2020-01-01`);
    expect(await screen.findByText(/^It had not collected any link/)).toBeVisible();
    expect(screen.queryByText(/No source that SENTINEL collects/)).not.toBeInTheDocument();
  });

  it("ignores a day that does not exist", async () => {
    const requests = stubApi();
    await renderApp(`${PAGE}?on=2026-13-45`);
    await screen.findByTestId("edge");
    expect(requests.some(({ searchParams }) => searchParams.has("on"))).toBe(false);
  });
});

describe("graph start", () => {
  it("offers exploited CVEs, and finds vendors", async () => {
    stubApi({
      "/api/v1/vendors": { items: [{ id: 7, name: "Acme", cve_count: 3, kev_count: 3 }], total: 1 },
    });
    await renderApp("/graph");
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
