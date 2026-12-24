import type { ReactNode } from "react";
import { Link } from "react-router";
import type { AttackKind } from "../api/client";
import { attackPath } from "../attack";

const LINK = "text-link underline underline-offset-4";
const CITATION = /\s*\(Citation: [^)]*\)/g;
// A Markdown link, or code in the HTML form that MITRE uses.
const MARKUP = /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|<code>(.*?)<\/code>/gs;
const OBJECT_URL =
  /^https?:\/\/attack\.mitre\.org\/(techniques|tactics|groups|software|campaigns|mitigations)\/([A-Z]+\d{4})(?:\/(\d{3}))?\/?$/;
const KIND_IN_URL: Record<string, AttackKind> = {
  techniques: "technique",
  tactics: "tactic",
  groups: "group",
  software: "software",
  campaigns: "campaign",
  mitigations: "mitigation",
};

interface Props {
  text: string;
  version: string | undefined;
}

/** MITRE's text with its links and code. The citations are listed apart from it. */
export function AttackText({ text, version }: Props) {
  const plain = text.replace(CITATION, "").replace(/^#+ /gm, "");
  const parts: ReactNode[] = [];
  let end = 0;
  for (const match of plain.matchAll(MARKUP)) {
    const [whole, label, url, code] = match;
    parts.push(plain.slice(end, match.index));
    parts.push(
      url ? (
        <TextLink key={match.index} url={url} label={label ?? url} version={version} />
      ) : (
        <code key={match.index} className="rounded bg-panel px-1 text-sm">
          {code}
        </code>
      ),
    );
    end = match.index + whole.length;
  }
  parts.push(plain.slice(end));
  return <p className="max-w-3xl whitespace-pre-line break-words leading-relaxed">{parts}</p>;
}

function TextLink({
  url,
  label,
  version,
}: { url: string; label: string } & Pick<Props, "version">) {
  const [, section = "", id, sub] = OBJECT_URL.exec(url) ?? [];
  const kind = KIND_IN_URL[section];
  if (kind && id) {
    return (
      <Link to={attackPath(kind, sub ? `${id}.${sub}` : id, version)} className={LINK}>
        {label}
      </Link>
    );
  }
  return (
    <a href={url} rel="noreferrer nofollow" className={LINK}>
      {label}
    </a>
  );
}
