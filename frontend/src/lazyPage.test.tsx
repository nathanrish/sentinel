import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Link, MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { PageErrors } from "./components/PageErrors";
import { lazyPage, loadOrReload } from "./lazyPage";

const gone = () => Promise.reject(new TypeError("Failed to fetch dynamically imported module"));

beforeEach(() => sessionStorage.clear());

describe("page code", () => {
  it("[S7-08.2] loads the tab again when a page's code is gone, once within a minute", async () => {
    const reload = vi.fn();
    const now = vi.spyOn(Date, "now").mockReturnValue(1_800_000_000_000);
    loadOrReload(gone, reload);
    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(1));

    now.mockReturnValue(1_800_000_030_000);
    await expect(loadOrReload(gone, reload)).rejects.toThrow("Failed to fetch");
    expect(reload).toHaveBeenCalledTimes(1);

    now.mockReturnValue(1_800_000_090_000);
    loadOrReload(gone, reload);
    await vi.waitFor(() => expect(reload).toHaveBeenCalledTimes(2));
  });

  it("[S7-08.3] says that a page can't be opened and still opens others", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    sessionStorage.setItem("sentinel-reloaded-for-code", String(Date.now()));
    const Broken = lazyPage("Broken", gone);
    render(
      <MemoryRouter initialEntries={["/broken"]}>
        <Link to="/works">Works</Link>
        <PageErrors>
          <Routes>
            <Route path="broken" element={<Broken />} />
            <Route path="works" element={<h1>It works</h1>} />
          </Routes>
        </PageErrors>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("This page could not be opened");
    expect(screen.getByRole("button", { name: "Load again" })).toBeVisible();
    await userEvent.click(screen.getByRole("link", { name: "Works" }));
    expect(await screen.findByRole("heading", { name: "It works" })).toBeVisible();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
