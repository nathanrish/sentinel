import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { ReadingList } from "../api/client";
import { page, renderApp, stubApi } from "../test/app";

const PATH = "/api/v1/reading-list";
const as = (role: string) => ({
  "/api/v1/session": { member: { name: "Asha", role }, sign_in: true },
});
const [known] = page.items;
if (!known?.kev) {
  throw new Error("The example has to be in KEV.");
}
const fresh = { ...known, cve_id: "CVE-2026-50002", name: "A new flaw", kev: null };

const list: ReadingList = {
  share: 0.05,
  model_version: "kev-30d-logistic/1",
  tested: {
    first_day: "2025-07-01",
    last_day: "2026-11-24",
    listed: 134,
    found: 62,
    found_by_epss: 41,
  },
  live: null,
  days: [
    {
      published_on: "2026-12-26",
      model_version: "kev-30d-logistic/1",
      issued_at: "2026-12-27T15:40:00Z",
      published: 45,
      items: [
        { cve_id: fresh.cve_id, vulnerability: fresh },
        { cve_id: known.cve_id, vulnerability: known },
        { cve_id: "CVE-2026-50003", vulnerability: null },
      ],
    },
    {
      published_on: "2026-12-24",
      model_version: "kev-30d-logistic/0",
      issued_at: "2026-12-25T15:40:00Z",
      published: 20,
      items: [{ cve_id: "CVE-2026-50004", vulnerability: null }],
    },
  ],
  missing: [{ published_on: "2026-12-25", reason: "EPSS had not scored the day." }],
};

describe("reading list", () => {
  it("[O5-01.7] shows a day's CVEs in reading order, and those in KEV by now", async () => {
    stubApi({ ...as("analyst"), [PATH]: list });
    await renderApp("/reading-list");
    const day = within(await screen.findByRole("region", { name: "Published on 26 Dec 2026" }));
    const items = day.getAllByRole("listitem");
    expect(day.getAllByRole("heading", { level: 3 }).map((item) => item.textContent)).toEqual([
      fresh.cve_id,
      known.cve_id,
      "CVE-2026-50003",
    ]);
    expect(within(items[0] as HTMLElement).queryByText(/^In KEV/)).not.toBeInTheDocument();
    expect(within(items[1] as HTMLElement).getByText(/^In KEV since/)).toBeVisible();
  });

  it("[O5-01.7] opens another day, and says that another model made its list", async () => {
    stubApi({ ...as("analyst"), [PATH]: list });
    await renderApp("/reading-list");
    await userEvent.click(await screen.findByRole("link", { name: /^24 Dec 2026/ }));
    const day = await screen.findByRole("region", { name: "Published on 24 Dec 2026" });
    expect(day).toHaveTextContent("CVE-2026-50004");
    expect(day).toHaveTextContent("the record above is not about this one");
  });

  it("[O5-01.8] says what such lists held and missed, and gives no probability", async () => {
    stubApi({ ...as("analyst"), [PATH]: list });
    await renderApp("/reading-list");
    const tested = await screen.findByRole("region", { name: "Test on past months" });
    expect(tested).toHaveTextContent("On such a list62 of 134 (46%)");
    expect(tested).toHaveTextContent("On an equally long list by EPSS41 of 134 (31%)");
    expect(tested).toHaveTextContent("On no such list72 of 134 (54%)");
    expect(screen.getByText(/^SENTINEL's own lists have no result yet/)).toBeVisible();
    const day = screen.getByRole("region", { name: "Published on 26 Dec 2026" });
    expect(day.textContent?.match(/[\d.]+%/g)).toEqual(["5%"]);
  });

  it("[O5-01.8] says when nobody knows how good the lists are", async () => {
    stubApi({ ...as("analyst"), [PATH]: { ...list, tested: null } });
    await renderApp("/reading-list");
    expect(await screen.findByText(/Nobody knows yet how good they are/)).toBeVisible();
  });

  it("[O5-01.9] names a day without a list and a CVE without its record", async () => {
    stubApi({ ...as("analyst"), [PATH]: list });
    await renderApp("/reading-list");
    expect(
      await screen.findByText("No list for 25 Dec 2026: EPSS had not scored the day."),
    ).toBeVisible();
    expect(screen.getByText("Its record has not been collected yet.")).toBeVisible();
    expect(screen.queryByRole("link", { name: "CVE-2026-50003" })).not.toBeInTheDocument();
  });

  it("[O5-01.10] keeps the list from viewers, in the menu too", async () => {
    const requests = stubApi(as("viewer"));
    await renderApp("/reading-list");
    expect(
      await screen.findByRole("heading", { name: "Only analysts can read this list" }),
    ).toBeVisible();
    expect(screen.queryByRole("link", { name: "Reading list" })).not.toBeInTheDocument();
    expect(requests.map(({ pathname }) => pathname)).not.toContain(PATH);
  });

  it("[O5-01.10] offers it to analysts in the menu", async () => {
    stubApi({ ...as("analyst"), [PATH]: list });
    await renderApp("/reading-list");
    expect(await screen.findByRole("link", { name: "Reading list" })).toBeVisible();
  });
});
