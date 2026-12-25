import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api, type TechniqueClaim } from "../api/client";
import { attackPath, CLAIM_TYPES, CLASSIFICATIONS } from "../attack";
import { formatCount } from "../format";
import { AttackNotice } from "./AttackRelease";
import { PageButtons } from "./PageButtons";
import { QueryState } from "./QueryState";

const PAGE_SIZE = 25;
const LINK = "text-link-underlined";

/** The techniques that sources link to a CVE. */
export function LinkedTechniques({ cveId }: { cveId: string }) {
  const query = useQuery({
    queryKey: ["technique-claims", cveId],
    queryFn: ({ signal }) => api.techniqueClaims(cveId, signal),
  });
  return (
    <section aria-labelledby="linked-techniques" className="mt-10">
      <h2 id="linked-techniques" className="text-xl font-semibold">
        ATT&amp;CK techniques
      </h2>
      <p className="mt-1 max-w-3xl text-muted">
        How attackers exploit this CVE and what they gain, as sources describe it.
      </p>
      <QueryState query={query} loadingLabel="Loading techniques…">
        {(claims) =>
          claims.length > 0 ? (
            <>
              <ul className="mt-4 grid gap-4">
                {groupByStatement(claims).map((group) => (
                  <Statement key={statementOf(group[0])} claims={group} />
                ))}
              </ul>
              <NewestAttackNotice />
            </>
          ) : (
            <p className="mt-4">
              No source that SENTINEL collects links this CVE to a technique. One may still apply.
            </p>
          )
        }
      </QueryState>
    </section>
  );
}

type Claims = [TechniqueClaim, ...TechniqueClaim[]];

function statementOf(claim: TechniqueClaim): string {
  return JSON.stringify([
    claim.source_name,
    claim.attack_version,
    claim.comment,
    claim.report_urls,
  ]);
}

/** A source often gives one comment for several techniques. Such claims are shown together. */
function groupByStatement(claims: TechniqueClaim[]): Claims[] {
  const groups = new Map<string, Claims>();
  for (const claim of claims) {
    const group = groups.get(statementOf(claim));
    if (group) {
      group.push(claim);
    } else {
      groups.set(statementOf(claim), [claim]);
    }
  }
  return [...groups.values()];
}

function Statement({ claims }: { claims: Claims }) {
  const [first] = claims;
  return (
    <li className="min-w-0 rounded-xl border border-line px-5 py-4">
      <dl className="grid gap-x-8 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
        {claims.map((claim) => (
          <div key={`${claim.type} ${claim.technique_id}`}>
            <dt className="text-sm text-muted">{CLAIM_TYPES[claim.type]}</dt>
            <dd className="mt-0.5 break-words">
              <Technique claim={claim} />
            </dd>
          </div>
        ))}
      </dl>
      {first.comment && (
        <p className="mt-4 max-w-3xl whitespace-pre-line break-words leading-relaxed">
          {first.comment}
        </p>
      )}
      <Origin claim={first} />
    </li>
  );
}

function Technique({ claim }: { claim: TechniqueClaim }) {
  const { technique, technique_id, replaced_by } = claim;
  if (!technique) {
    return <>{technique_id} (not in the ATT&amp;CK release that SENTINEL has)</>;
  }
  return (
    <>
      <Link to={attackPath("technique", technique.attack_id, undefined)} className={LINK}>
        {technique.name}
      </Link>{" "}
      <span className="text-sm text-muted">{technique.attack_id}</span>
      {replaced_by && (
        <span className="mt-1 block text-sm">
          MITRE revoked it. Replaced by{" "}
          <Link to={attackPath("technique", replaced_by.attack_id, undefined)} className={LINK}>
            {replaced_by.name}
          </Link>{" "}
          ({replaced_by.attack_id}).
        </span>
      )}
    </>
  );
}

function Origin({ claim }: { claim: TechniqueClaim }) {
  return (
    <p className="mt-3 break-words text-sm text-muted">
      {CLASSIFICATIONS[claim.classification]}{" "}
      <a href={claim.source_url} rel="noreferrer" className={LINK}>
        {claim.source_name}
      </a>{" "}
      for ATT&amp;CK {claim.attack_version}. Reports:{" "}
      {claim.report_urls.map((url, position) => (
        <span key={url}>
          {position > 0 && ", "}
          <Report url={url} />
        </span>
      ))}
    </p>
  );
}

function Report({ url }: { url: string }) {
  if (!/^https?:\/\//i.test(url) || !URL.canParse(url)) {
    return url;
  }
  return (
    <a href={url} title={url} rel="noreferrer nofollow" className={LINK}>
      {new URL(url).hostname.replace(/^www\./, "")}
    </a>
  );
}

function NewestAttackNotice() {
  const { data } = useQuery({
    queryKey: ["attack-releases"],
    queryFn: ({ signal }) => api.attackReleases(signal),
  });
  const newest = data?.[0];
  return newest ? <AttackNotice release={newest} /> : null;
}

interface ExploitedWithProps {
  attackId: string;
  version: string | undefined;
}

/** The exploited CVEs that sources link to a technique. */
export function ExploitedWith({ attackId, version }: ExploitedWithProps) {
  const [page, setPage] = useState(1);
  const request = { version, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE };
  const query = useQuery({
    queryKey: ["technique-vulnerabilities", attackId, request],
    queryFn: ({ signal }) => api.techniqueVulnerabilities(attackId, request, signal),
    placeholderData: keepPreviousData,
  });
  return (
    <section aria-labelledby="exploited-cves" className="mt-10">
      <h2 id="exploited-cves" className="text-xl font-semibold">
        Exploited CVEs
      </h2>
      <QueryState query={query} loadingLabel="Loading CVEs…">
        {({ items, total }) =>
          total > 0 ? (
            <>
              <p className="mt-1 text-muted">
                {formatCount(total)} {total === 1 ? "link" : "links"} to exploited CVEs, newest CVE
                first.
              </p>
              <ul aria-label="Exploited CVEs" className="mt-4 grid gap-4">
                {items.map((claim) => (
                  <ExploitedCve
                    key={`${claim.cve_id} ${claim.type} ${claim.technique_id} ${claim.source_name}`}
                    claim={claim}
                    attackId={attackId}
                  />
                ))}
              </ul>
              {total > PAGE_SIZE && (
                <PageButtons page={page} hasMore={page * PAGE_SIZE < total} onChange={setPage} />
              )}
            </>
          ) : (
            <p className="mt-2 max-w-3xl">
              No source that SENTINEL collects links an exploited CVE to this technique. Attackers
              may still use it with one.
            </p>
          )
        }
      </QueryState>
    </section>
  );
}

function ExploitedCve({ claim, attackId }: { claim: TechniqueClaim; attackId: string }) {
  return (
    <li className="min-w-0 rounded-xl border border-line px-5 py-4">
      <p className="text-sm text-muted">{CLAIM_TYPES[claim.type]}</p>
      <p className="mt-0.5 break-words">
        <Link to={`/vulnerabilities/${claim.cve_id}`} className={`${LINK} tabular-nums`}>
          {claim.cve_id}
        </Link>{" "}
        {claim.cve_name}
      </p>
      {claim.technique_id !== attackId && (
        <p className="mt-1 text-sm">
          The source names {claim.technique_id}, which this technique replaced.
        </p>
      )}
      {claim.comment && (
        <details className="mt-2">
          <summary className="cursor-pointer text-link">What the source says</summary>
          <p className="mt-2 max-w-3xl whitespace-pre-line break-words leading-relaxed">
            {claim.comment}
          </p>
        </details>
      )}
      <Origin claim={claim} />
    </li>
  );
}
