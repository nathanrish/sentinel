import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test } from "vitest";
import { failure, renderApp, stubApi } from "../test/app";

const SESSION = "/api/v1/session";
const asha = { member: { name: "Asha", role: "analyst" }, sign_in: true };
const nobody = { member: null, sign_in: true };

test("[G1-01.9] a visitor can sign in", async () => {
  stubApi({ [SESSION]: nobody });
  await renderApp("/command-center");
  const link = await screen.findByRole("link", { name: "Sign in with Google" });
  expect(link).toHaveAttribute("href", "/api/v1/sign-in");
  expect(screen.queryByText(/not signed in/)).not.toBeInTheDocument();
});

test("[G1-01.9] a failed sign-in says so", async () => {
  stubApi({ [SESSION]: nobody });
  await renderApp("/command-center?sign-in=failed");
  expect(await screen.findByText(/You are not signed in/)).toBeVisible();
});

test("[G1-01.9] a signed-in person sees their role and can sign out", async () => {
  const answers = [asha, { status: 200, body: {} }, nobody];
  stubApi({ [SESSION]: () => answers.shift() });
  await renderApp("/command-center");
  expect(await screen.findByText("Asha")).toBeVisible();
  expect(screen.getByText("analyst")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect(await screen.findByRole("link", { name: "Sign in with Google" })).toBeVisible();
  expect(screen.queryByText("Asha")).not.toBeInTheDocument();
});

test("[G1-01.9] a failed sign-out says so", async () => {
  const answers = [asha, failure(500, "Down.")];
  stubApi({ [SESSION]: () => answers.shift() });
  await renderApp("/command-center");
  await userEvent.click(await screen.findByRole("button", { name: "Sign out" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("You are still signed in.");
});

test("[G1-01.8] a server without sign-in shows no link", async () => {
  const requests = stubApi({ [SESSION]: { member: null, sign_in: false } });
  await renderApp("/command-center");
  await waitFor(() => expect(requests.map((url) => url.pathname)).toContain(SESSION));
  expect(screen.queryByRole("link", { name: /Sign in/ })).not.toBeInTheDocument();
});
