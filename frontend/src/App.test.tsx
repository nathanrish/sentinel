import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { failure, page, renderApp, stubApi } from "./test/app";

describe("application shell", () => {
  it("[S0-05.1] lists only features that work", async () => {
    stubApi();
    await renderApp("/command-center");
    const links = within(screen.getByRole("navigation", { name: "Main" })).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      "Command center",
      "Vulnerabilities",
      "ATT&CK",
      "Graph",
      "Certificates",
      "KEV forecast",
      "Defence scenarios",
      "Tabletop exercises",
      "Quantum readiness",
      "Blog",
      "Sources",
    ]);
    for (const link of links) {
      await userEvent.click(link);
      const name = link.textContent ?? "";
      expect(await screen.findByRole("heading", { level: 1, name })).toBeVisible();
    }
  });

  it("[S0-05.2] shows a not-found page that links back", async () => {
    stubApi();
    await renderApp("/nothing");
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeVisible();
    await userEvent.click(screen.getByRole("link", { name: "Go to vulnerabilities" }));
    expect(await screen.findByRole("heading", { name: "Vulnerabilities" })).toBeVisible();
  });

  it("[S0-05.3] shows an error and recovers on retry", async () => {
    let calls = 0;
    stubApi({
      "/api/v1/vulnerabilities": () =>
        calls++ === 0 ? failure(500, "The server could not complete the request.") : page,
    });
    await renderApp("/vulnerabilities");
    expect(await screen.findByRole("alert")).toHaveTextContent("could not complete the request");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Acme Gateway flaw")).toBeVisible();
  });

  it("[S3-02.8] carries the notice that NVD's terms require", async () => {
    stubApi();
    await renderApp("/command-center");
    expect(
      screen.getByText(
        "This product uses data from the NVD API but is not endorsed or certified by the NVD.",
      ),
    ).toBeVisible();
  });
});
