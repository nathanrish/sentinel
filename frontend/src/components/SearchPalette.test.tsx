import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { attackPage, renderApp, stubApi } from "../test/app";

const byKind = (url: URL) =>
  url.searchParams.get("kind") === "technique"
    ? attackPage
    : { ...attackPage, items: [], total: 0 };

describe("search from anywhere", () => {
  it("[S7-04.1] lists CVEs, ATT&CK entries and pages apart", async () => {
    const requests = stubApi({ "/api/v1/attack/objects": byKind });
    await renderApp("/sources");
    await userEvent.click(screen.getByRole("button", { name: /^Search/ }));
    await userEvent.type(screen.getByRole("combobox"), "ce");
    const cves = await screen.findByRole("group", { name: "CVEs" });
    expect(within(cves).getByRole("option")).toHaveTextContent("CVE-2026-1001Acme Gateway flaw");
    const attack = await screen.findByRole("group", { name: "ATT&CK" });
    expect(within(attack).getByRole("option")).toHaveTextContent("PowerShellTechnique T1059.001");
    expect(screen.getByRole("group", { name: "Pages" })).toHaveTextContent("Command center");
    expect(requests.some((url) => url.search.includes("scope=all&search=ce"))).toBe(true);
  });

  it("[S7-04.2] opens the chosen result by keyboard and returns the focus on Escape", async () => {
    stubApi({ "/api/v1/attack/objects": byKind });
    await renderApp("/sources");
    const button = screen.getByRole("button", { name: /^Search/ });
    button.focus();
    await userEvent.keyboard("{Control>}k{/Control}");
    expect(screen.getByRole("combobox")).toHaveFocus();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(button).toHaveFocus();

    await userEvent.keyboard("{Control>}k{/Control}power");
    await screen.findByRole("option", { name: /PowerShell/ });
    await userEvent.keyboard("{ArrowDown}");
    expect(screen.getByRole("option", { name: /PowerShell/ })).toHaveAttribute(
      "aria-selected",
      "true",
    );
    await userEvent.keyboard("{Enter}");
    await waitFor(() =>
      expect(screen.getByTestId("address")).toHaveTextContent("/attack/technique/T1059.001"),
    );
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
