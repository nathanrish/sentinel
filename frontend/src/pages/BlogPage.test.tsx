import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { citedSources, KINDS, parts, passages, type Source } from "../blog/model";
import { POSTS } from "../blog/posts";
import { SOURCES, type SourceId } from "../blog/sources";
import { renderApp, stubApi } from "../test/app";

const cites = (text: string) =>
  parts(text).flatMap((part) => ("cite" in part ? [part.cite as string] : []));

const estimates = "/blog/how-large-a-quantum-computer-breaks-rsa";

describe("blog", () => {
  it("[B1-01.1] lists each article with its date, topics and kinds of source", async () => {
    stubApi();
    await renderApp("/blog");
    const articles = screen.getAllByRole("article");
    expect(articles).toHaveLength(POSTS.length);
    const [lead] = articles;
    expect(lead).toHaveTextContent("27 Dec 2026 · Post-quantum cryptography, Security in the age");
    expect(lead).toHaveTextContent(
      "11 sources: 5 official documents, 1 expert statement, 5 company publications",
    );
  });

  it("[B1-01.2] narrows the list to a topic and keeps it in the address", async () => {
    stubApi();
    await renderApp("/blog");
    const topics = within(screen.getByRole("navigation", { name: "Topics" }));
    await userEvent.click(topics.getByRole("link", { name: "Security in the age of AI" }));
    expect(screen.getByTestId("address")).toHaveTextContent("/blog?topic=ai-security");
    expect(screen.getAllByRole("article")).toHaveLength(3);
    expect(screen.queryByRole("link", { name: /^How large a quantum computer/ })).toBeNull();
  });

  it("[B1-01.3] says that an article does not exist", async () => {
    stubApi();
    await renderApp("/blog/nothing");
    expect(screen.getByRole("heading", { name: "Article not found" })).toBeVisible();
    await userEvent.click(screen.getByRole("link", { name: "Go to the blog" }));
    expect(screen.getByRole("heading", { level: 1, name: "Blog" })).toBeVisible();
  });

  it.each(POSTS)("[B1-02.1] numbers the citations of $slug in order", async (post) => {
    stubApi();
    await renderApp(`/blog/${post.slug}`);
    const entries = screen.getAllByTestId("source");
    const links = screen.getAllByRole("link", { name: /^Source \d+: / });
    let highest = 0;
    for (const link of links) {
      const number = Number(link.textContent);
      expect(number).toBeLessThanOrEqual(highest + 1);
      highest = Math.max(highest, number);
      expect(link).toHaveAttribute("href", `#${entries[number - 1]?.id}`);
    }
    expect(highest).toBe(entries.length);
  });

  it("[B1-02.2] tells what kind of source it is and how much was read", async () => {
    stubApi();
    await renderApp(estimates);
    const [first] = screen.getAllByTestId("source");
    expect(first).toHaveTextContent("Craig Gidney. arXiv:2505.15917, 21 May 2025.");
    expect(first).toHaveTextContent("Preprint, not peer reviewed");
    expect(first).toHaveTextContent("Abstract used");
    expect(within(first as HTMLElement).getByRole("link")).toHaveAttribute(
      "href",
      "https://arxiv.org/abs/2505.15917",
    );
  });

  it.each(POSTS)("[B1-02.3] ties every passage of $slug to a known source", (post) => {
    for (const passage of post.blocks.flatMap(passages)) {
      expect(cites(passage), passage).not.toHaveLength(0);
      for (const id of cites(passage)) {
        expect(Object.keys(SOURCES), passage).toContain(id);
      }
    }
  });

  it("[B1-02.3] lists no source that nothing cites, and only secure addresses", () => {
    const cited = new Set(POSTS.flatMap(citedSources));
    for (const [id, source] of Object.entries<Source>(SOURCES)) {
      expect(cited, id).toContain(id as SourceId);
      expect(source.url).toMatch(/^https:\/\//);
      expect(KINDS).toHaveProperty(source.kind);
    }
    expect(new Set(POSTS.map(({ slug }) => slug)).size).toBe(POSTS.length);
  });

  it("[B1-02.4] says who wrote it", async () => {
    stubApi();
    await renderApp(estimates);
    expect(screen.getByText(/written by Claude, an AI model made by Anthropic/)).toBeVisible();
    expect(document.title).toMatch(/^How large a quantum computer/);
  });

  it("[B1-03.1] shows a chart's source and its data as a table", async () => {
    stubApi();
    await renderApp(estimates);
    const chart = within(screen.getByRole("region", { name: "Physical qubits to break RSA-2048" }));
    expect(chart.getByText(/Estimates on paper, not measurements/)).toBeVisible();
    expect(chart.getAllByRole("link", { name: /^Source \d/ })).toHaveLength(3);
    await userEvent.click(chart.getByRole("button", { name: /^Show table/ }));
    expect(
      chart.getByRole("row", { name: "October 2026, cat qubits 22,593, 3.14 days" }),
    ).toBeVisible();
  });
});
