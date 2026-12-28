import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { attackMatrix, forecastOverview, overview, renderApp, source, stubApi } from "../test/app";

const panel = async (name: string) => within(await screen.findByRole("region", { name }));
const CHARTS = [
  "Added to KEV",
  "Exploited by vendor",
  "Severity against likelihood",
  "Weaknesses behind them",
  "Likelihood rising fastest",
  "Techniques by the groups that use them",
];

describe("command center", () => {
  it("[S7-02.1] shows totals, exploited CVEs, the forecast and each source", async () => {
    stubApi();
    await renderApp("/command-center");
    expect(await screen.findByText("2,000")).toBeVisible();
    // The last complete week, not the one in progress.
    expect(screen.getByText("60")).toBeVisible();
    expect(screen.getByText("42 the week before")).toBeVisible();
    expect(await screen.findByText("4 to 19")).toBeVisible();
    const newest = await panel("Newest in KEV");
    expect(newest.getAllByRole("link", { name: /^CVE-/ })[0]).toHaveTextContent("CVE-2026-1001");
    expect((await panel("Sources")).getByText("CISA KEV")).toBeVisible();
    expect((await panel("Sources")).getByText("Up to date")).toBeVisible();
  });

  it("[S7-02.2] applies each filter to every panel and keeps it in the address", async () => {
    stubApi();
    await renderApp("/command-center");
    expect(await screen.findByText("3 of 3 exploited CVEs")).toBeVisible();

    await userEvent.click(screen.getByRole("radio", { name: "90 days" }));
    expect(screen.getByText("2 of 3 exploited CVEs")).toBeVisible();
    expect(screen.getByTestId("address")).toHaveTextContent("/command-center?period=90d");

    await userEvent.click(screen.getByRole("radio", { name: "12 months" }));
    await userEvent.click(screen.getByRole("button", { name: /Acme/ }));
    expect(screen.getByTestId("address")).toHaveTextContent("/command-center?vendor=Acme");
    expect(await panel("Exploited Acme products")).toBeDefined();
    const newest = await panel("Newest in KEV");
    expect(newest.queryByText("Globex Mail")).toBeNull();
    expect((await panel("Weaknesses behind them")).queryByText(/CWE-79/)).toBeNull();

    await userEvent.click(screen.getByRole("checkbox", { name: "Known ransomware use" }));
    expect(screen.getByText("1 of 3 exploited CVEs")).toBeVisible();
    expect(screen.getByTestId("address")).toHaveTextContent(
      "/command-center?vendor=Acme&ransomware=known",
    );

    await userEvent.click(screen.getByRole("button", { name: "Remove the filter Acme" }));
    expect(screen.getByTestId("address")).toHaveTextContent("/command-center?ransomware=known");
  });

  it("restores the filters from the address", async () => {
    stubApi();
    await renderApp("/command-center?period=90d&vendor=Globex");
    expect(await screen.findByText("1 of 3 exploited CVEs")).toBeVisible();
    expect(screen.getByRole("radio", { name: "90 days" })).toBeChecked();
  });

  it.each(CHARTS)("[S7-02.3] states the basis of %s and shows it as a table", async (name) => {
    stubApi();
    await renderApp("/command-center");
    const chart = await panel(name);
    expect(
      chart.getByText(/(CISA KEV, CVEs added|EPSS by FIRST, all|MITRE ATT&CK for)/),
    ).toBeVisible();
    await userEvent.click(chart.getByRole("button", { name: `Show table of ${name}` }));
    expect(chart.getAllByRole("row").length).toBeGreaterThan(1);
  });

  it("[S7-02.4] says what was not collected and shows no zero for it", async () => {
    stubApi({
      "/api/v1/sources": [{ ...source, freshness: "never_collected", last_success_at: null }],
      "/api/v1/overview": {
        ...overview,
        severities: [],
        landscape: [],
        exploited: [],
        epss: null,
      },
      "/api/v1/forecasts/kev-weekly": { ...forecastOverview, next: null },
      "/api/v1/attack/matrix": { ...attackMatrix, release: null, tactics: [], techniques: [] },
    });
    await renderApp("/command-center");
    expect(await screen.findAllByText("Not collected yet")).toHaveLength(4);
    expect(await screen.findByText("ATT&CK has not been collected yet.")).toBeVisible();
    expect(screen.getByText(/The CVE List has not been collected yet/)).toBeVisible();
    expect(screen.getByText("EPSS has not been collected yet.")).toBeVisible();
    expect(screen.queryByText("0")).toBeNull();
  });

  it("[S7-02.4] does not compare scores of two models", async () => {
    stubApi({ "/api/v1/overview": { ...overview, epss: { ...overview.epss, rises: null } } });
    await renderApp("/command-center");
    expect(await screen.findByText(/Scores of two models cannot be compared/)).toBeVisible();
  });

  it("[S7-02.5] draws the flat map without 3D graphics", async () => {
    stubApi();
    await renderApp("/command-center");
    const landscape = await panel("A year of disclosures");
    expect(landscape.queryByRole("radio", { name: "3D" })).toBeNull();
    expect(landscape.getByRole("radio", { name: "Flat" })).toBeChecked();
    expect(landscape.getByRole("img")).toBeVisible();
    await userEvent.click(landscape.getByRole("radio", { name: "Table" }));
    expect(landscape.getByRole("row", { name: /^14 Dec 2026.* 58 .* 2 2$/ })).toBeVisible();
  });
});
