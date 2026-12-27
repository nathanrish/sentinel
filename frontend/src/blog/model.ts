import type { SourceId } from "./sources";

export const TOPICS = {
  "post-quantum": "Post-quantum cryptography",
  "ai-security": "Security in the age of AI",
} as const;

export type Topic = keyof typeof TOPICS;

export const KINDS = {
  "peer-reviewed": { label: "Peer-reviewed paper", many: "peer-reviewed papers" },
  preprint: { label: "Preprint, not peer reviewed", many: "preprints" },
  official: { label: "Government or standards body", many: "official documents" },
  experts: { label: "Statement by a group of experts", many: "expert statements" },
  company: { label: "Company's own publication", many: "company publications" },
} as const;

export type SourceKind = keyof typeof KINDS;

export const READ = {
  whole: "Full text used",
  most: "Most of the text used",
  abstract: "Abstract used",
} as const;

export interface Source {
  title: string;
  authors: string;
  /** The day of the version that was read, or its month if the day is not known. */
  date: string;
  kind: SourceKind;
  /** Where it appeared, such as a journal, an archive or an agency. */
  venue: string;
  url: string;
  read: keyof typeof READ;
}

export interface Mark {
  label: string;
  value: number;
  /** The value in words, with its unit. */
  shown: string;
  /** A second kind of mark in the same chart, such as the same test with protections switched on. */
  muted?: boolean;
}

/** Text may hold citations, such as `[@fips-203]`. */
export type Block =
  | { type: "heading"; text: string }
  | { type: "text"; text: string }
  | { type: "list"; items: string[] }
  | { type: "table"; caption: string; headings: string[]; rows: string[][] }
  | {
      type: "chart";
      title: string;
      /** A logarithmic scale has no zero, so it is drawn with dots and not with bars. */
      scale: "linear" | "logarithmic";
      /** The end of a linear scale. */
      highest?: number;
      valueHeading: string;
      marks: Mark[];
      /** What was measured, its limits, and the citation. */
      basis: string;
    }
  /** What SENTINEL concludes itself, kept apart from what the sources say. */
  | { type: "reading"; text: string };

export interface Post {
  slug: string;
  title: string;
  summary: string;
  publishedOn: string;
  topics: Topic[];
  blocks: Block[];
}

const CITATION = /\[@([a-z0-9-]+)\]/g;

export type Part = { text: string } | { cite: SourceId };

/** Take a text apart into plain text and citations. */
export function parts(text: string): Part[] {
  const found: Part[] = [];
  let end = 0;
  for (const match of text.matchAll(CITATION)) {
    if (match.index > end) {
      found.push({ text: text.slice(end, match.index) });
    }
    found.push({ cite: match[1] as SourceId });
    end = match.index + match[0].length;
  }
  if (end < text.length) {
    found.push({ text: text.slice(end) });
  }
  return found;
}

/** Every text in a block that states something, one by one. Each needs its own citation. */
export function passages(block: Block): string[] {
  switch (block.type) {
    case "heading":
      return [];
    case "text":
    case "reading":
      return [block.text];
    case "list":
      return block.items;
    case "table":
      return block.rows.map((row) => row.join(" "));
    case "chart":
      return [block.basis];
  }
}

/** The sources of a post in the order in which it first cites them. */
export function citedSources(post: Post): SourceId[] {
  const ids = post.blocks
    .flatMap(passages)
    .flatMap(parts)
    .flatMap((part) => ("cite" in part ? [part.cite] : []));
  return [...new Set(ids)];
}
