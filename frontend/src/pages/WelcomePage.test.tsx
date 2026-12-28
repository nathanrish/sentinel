import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { failure, renderApp, stubApi } from "../test/app";

vi.mock("../welcome/PointField", () => ({
  default: ({ paused, still }: { paused: boolean; still: boolean }) => (
    <div data-testid="field" data-paused={paused} data-still={still} />
  ),
}));

const DOWN = {
  "/api/v1/overview": failure(503, "The database is down."),
  "/api/v1/forecasts/kev-weekly": failure(503, "The database is down."),
  "/api/v1/sources": failure(503, "The database is down."),
};

const draw3d = () =>
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({} as never);

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("front page", () => {
  it("[S7-06.1] says what SENTINEL does and leads to the command center", async () => {
    stubApi();
    await renderApp("/");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/few that attackers use/);
    expect(screen.getByText(/^SENTINEL reads the public record/)).toBeVisible();
    const main = within(screen.getByRole("main"));
    const [first] = main.getAllByRole("link", { name: "Open the command center" });
    await userEvent.click(first as HTMLElement);
    expect(await screen.findByRole("heading", { level: 1, name: "Command center" })).toBeVisible();
    await userEvent.click(screen.getByRole("link", { name: "SENTINEL, front page" }));
    expect(
      await screen.findByRole("heading", { level: 1, name: /few that attackers use/ }),
    ).toBeVisible();
  });

  it("[S7-06.2] shows the current numbers and who they come from", async () => {
    stubApi();
    await renderApp("/");
    expect(
      await screen.findByRole("heading", { name: /^[\d,]+ vulnerabilities on record$/ }),
    ).toBeVisible();
    expect(
      screen.getByRole("heading", { name: /^\d+ of them are known to be exploited$/ }),
    ).toBeVisible();
    expect(screen.getByText(/^CISA, the cyber security agency/)).toBeVisible();
    expect(
      await screen.findByRole("heading", { name: "4 to 19 more expected next week" }),
    ).toBeVisible();
    expect(
      within(await screen.findByRole("list", { name: "Sources" })).getByText("CISA KEV"),
    ).toBeVisible();
  });

  it("[S7-06.3] explains SENTINEL without data and without 3D graphics", async () => {
    stubApi(DOWN);
    await renderApp("/");
    expect(screen.queryByTestId("field")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Pause motion" })).not.toBeInTheDocument();
    for (const name of [
      "It reads the public record",
      "It finds the few that are exploited",
      "It connects flaws, techniques and attackers",
      "It forecasts, and keeps score",
      "It helps you prepare",
    ]) {
      expect(screen.getByRole("heading", { name })).toBeVisible();
    }
    expect(screen.getByRole("main").textContent).not.toMatch(/\d/);
  });

  it("[S7-06.4] stops the moving pictures when they are paused", async () => {
    draw3d();
    stubApi();
    await renderApp("/");
    expect(await screen.findByTestId("field")).toHaveAttribute("data-paused", "false");
    await userEvent.click(screen.getByRole("button", { name: "Pause motion" }));
    expect(screen.getByTestId("field")).toHaveAttribute("data-paused", "true");
    await userEvent.click(screen.getByRole("button", { name: "Play motion" }));
    expect(screen.getByTestId("field")).toHaveAttribute("data-paused", "false");
  });

  it("[S7-06.4] never moves for a visitor who asked for less motion", async () => {
    draw3d();
    vi.stubGlobal("matchMedia", () => ({ matches: true }));
    stubApi();
    await renderApp("/");
    const field = await screen.findByTestId("field");
    expect(field).toHaveAttribute("data-paused", "true");
    expect(field).toHaveAttribute("data-still", "true");
  });

  it("[S7-06.7] leads to the blog", async () => {
    stubApi();
    await renderApp("/");
    await userEvent.click(screen.getByRole("link", { name: "Read the research blog" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Blog" })).toBeVisible();
  });

  it("[S7-06.5] sends an old address of the command center on with its filters", async () => {
    stubApi();
    await renderApp("/?period=90d&vendor=Globex");
    expect(await screen.findByRole("heading", { level: 1, name: "Command center" })).toBeVisible();
    expect(await screen.findByRole("button", { name: "Remove the filter Globex" })).toBeVisible();
  });
});
