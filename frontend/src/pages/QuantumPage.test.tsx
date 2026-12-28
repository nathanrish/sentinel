import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Deadlines, timeLeft } from "../quantum/Deadlines";
import { quantumStandards, renderApp, stubApi } from "../test/app";

const cards = async () =>
  within(await screen.findByRole("list", { name: "Algorithms" })).getAllByRole("listitem");

describe("quantum readiness", () => {
  it("[Q2-01.3] names for each deadline whom it binds, with a link to its source", async () => {
    stubApi();
    await renderApp("/quantum");
    const panel = within(await screen.findByRole("region", { name: "Deadlines" }));
    const rows = panel.getAllByRole("listitem");
    expect(rows).toHaveLength(quantumStandards.deadlines.length);
    quantumStandards.deadlines.forEach(({ statement, binds, source, url }, index) => {
      const row = within(rows[index] as HTMLElement);
      expect(row.getByRole("heading", { name: statement })).toBeVisible();
      expect(row.getByText(`Applies to: ${binds}`)).toBeVisible();
      expect(row.getByRole("link", { name: source })).toHaveAttribute("href", url);
    });
    expect(panel.getByText(/last checked on 27 Dec 2026/)).toBeVisible();

    await userEvent.click(panel.getByRole("button", { name: "Show table of Deadlines" }));
    expect(panel.getAllByRole("row")).toHaveLength(quantumStandards.deadlines.length + 1);
  });

  it("[Q2-01.3] tells finished standards from those in development", async () => {
    stubApi();
    await renderApp("/quantum");
    const panel = within(await screen.findByRole("region", { name: "Standards to move to" }));
    expect(panel.getAllByText("Final since 13 Aug 2024")).toHaveLength(3);
    expect(panel.getAllByText("Still in development")).toHaveLength(2);
    expect(panel.getByRole("link", { name: "FIPS 203 for ML-KEM" })).toHaveAttribute(
      "href",
      "https://csrc.nist.gov/pubs/fips/203/final",
    );
  });

  it("[Q3-01.5] says what each entered name means, and calls none safe", async () => {
    stubApi();
    await renderApp("/quantum");
    await cards();
    await userEvent.type(
      screen.getByRole("textbox", { name: "Names of algorithms or cipher suites" }),
      "RSA-2048, MD5{enter}AES-256{enter}Falcon-512{enter}{enter}FROBNITZ",
    );
    await userEvent.click(screen.getByRole("button", { name: "Check names" }));
    expect(await screen.findByRole("heading", { name: "FROBNITZ" })).toBeVisible();
    const [rsa, md5, aes, falcon, unknown] = await cards();
    expect(rsa).toHaveTextContent(/Quantum-vulnerable.*could be decrypted later.*Signs/);
    expect(md5).toHaveTextContent("Weak today");
    expect(aes).toHaveTextContent("Symmetric or hash");
    expect(falcon).toHaveTextContent("Not yet standardised");
    expect(unknown).toHaveTextContent(/Unknown.*says nothing about its strength/);
    expect(unknown).toHaveTextContent("Not understood: FROBNITZ");
    expect(screen.getByRole("main")).not.toHaveTextContent(/\bsafe\b/i);
  });

  it("[Q3-01.6] shows the names of the address, and examples without any", async () => {
    stubApi();
    await renderApp("/quantum?name=MD5&name=ML-KEM-768");
    expect(await cards()).toHaveLength(2);
    expect(screen.queryByText("Four examples:")).not.toBeInTheDocument();
    expect(screen.getByRole("textbox")).toHaveValue("MD5\nML-KEM-768");
    await userEvent.clear(screen.getByRole("textbox"));
    await userEvent.click(screen.getByRole("button", { name: "Check names" }));
    expect(await screen.findByText("Four examples:")).toBeVisible();
  });
});

describe("time until a deadline", () => {
  it.each([
    ["2026-12-31", "4 days left"],
    ["2026-12-28", "1 day left"],
    ["2026-12-27", "today"],
    ["2026-12-26", "passed"],
    ["2027-12-31", "12 months left"],
    ["2030-12-31", "4 years left"],
  ])("until %s: %s", (by, expected) => {
    expect(timeLeft(by, new Date("2026-12-27T18:00:00Z"))).toBe(expected);
  });

  it("[Q2-01.3] still shows deadlines that have all passed", () => {
    render(
      <Deadlines
        deadlines={quantumStandards.deadlines}
        checkedOn={quantumStandards.checked_on}
        now={new Date("2040-01-01T00:00:00Z")}
      />,
    );
    expect(screen.getAllByText(/, passed$/)).toHaveLength(quantumStandards.deadlines.length);
  });
});
