import { useQuery } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import { Link } from "react-router";
import {
  type ActorRecord,
  type AttackDetail,
  api,
  type ClaimedName,
  type GroupNames as Names,
} from "../api/client";
import { attackPath, CLASSIFICATIONS } from "../attack";
import { formatQuantity } from "../format";
import { QueryState } from "./QueryState";
import { Report } from "./Report";

const LINK = "text-link-underlined";

/** Names are the same whatever their case, spaces and punctuation (ADR-027). */
const fold = (name: string) =>
  name
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, "");

interface Props {
  group: AttackDetail;
  version: string | undefined;
}

/** Who uses the names of a group, and for whom. No side is taken where sources differ. */
export function GroupNames({ group, version }: Props) {
  const query = useQuery({
    queryKey: ["group-names", group.attack_id, version],
    queryFn: ({ signal }) => api.groupNames(group.attack_id, version, signal),
  });
  return (
    <section aria-labelledby="names" className="mt-10">
      <h2 id="names" className="text-xl font-semibold">
        Who uses which name
      </h2>
      <p className="mt-1 max-w-3xl text-muted">
        Companies name the groups that they track themselves, and disagree on which names mean the
        same group. SENTINEL takes no side.
      </p>
      <QueryState query={query} loadingLabel="Loading names…">
        {(found) => <Content found={found} group={group} version={version} />}
      </QueryState>
    </section>
  );
}

function Content({ found, group, version }: Props & { found: Names }) {
  const { names, records } = found;
  const own = new Set(names.map(({ name }) => fold(name)));
  // The name is used for another ATT&CK group, for an entry whose main name the group does not have, or by one
  // source for several entries.
  const isAmbiguous = ({ claims }: ClaimedName) =>
    new Set(claims.map(({ source_name }) => source_name)).size < claims.length ||
    claims.some(({ holder, attack_id }) => !attack_id && !own.has(fold(holder)));
  const differing = names.filter(isAmbiguous);
  const agreed = names.filter((name) => !isAmbiguous(name));
  return (
    <>
      {differing.length > 0 ? (
        <>
          <p className="mt-4 flex max-w-3xl items-start gap-2">
            <TriangleAlert aria-hidden="true" className="mt-1 size-4 shrink-0 text-warning" />
            Sources use {differing.length === 1 ? "this name" : "these names"} for more than one
            entry, or for one with another main name.
          </p>
          <NameTable
            label="Names that sources use differently"
            names={differing}
            {...{ group, version }}
          />
        </>
      ) : (
        <p className="mt-4 max-w-3xl">
          No source that SENTINEL collects uses one of these names for more than one entry, or for
          one with another main name.
        </p>
      )}
      {agreed.length > 0 && (
        <details className="mt-4">
          <summary className="text-link">
            {differing.length > 0 ? "Other names" : "All names"} ({agreed.length})
          </summary>
          <NameTable label="Names used for this group" names={agreed} {...{ group, version }} />
        </details>
      )}
      {records.length > 0 && (
        <>
          <h3 className="mt-8 font-semibold">Entries of other sources that share a name</h3>
          <p className="mt-1 max-w-3xl text-muted">
            A shared name does not make them the same group.
          </p>
          <ul aria-label="Entries that share a name" className="mt-4 grid gap-4">
            {records.map((record) => (
              <Entry key={`${record.source_name} ${record.name}`} {...{ record, group, version }} />
            ))}
          </ul>
        </>
      )}
    </>
  );
}

function NameTable({
  label,
  names,
  group,
  version,
}: Props & { label: string; names: ClaimedName[] }) {
  return (
    <div className="mt-3 panel overflow-x-auto">
      <table aria-label={label} className="w-full text-left">
        <thead className="bg-raised/50 text-sm text-muted">
          <tr>
            <th scope="col" className="px-4 py-3 font-medium">
              Name
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Used for
            </th>
          </tr>
        </thead>
        <tbody>
          {names.map(({ name, claims }) => (
            <tr key={name} className="border-t border-line align-top">
              <th scope="row" className="px-4 py-3 font-medium">
                {name}
              </th>
              <td className="px-4 py-3">
                <ul className="grid gap-1">
                  {claims.map(({ source_name, holder, attack_id }) => (
                    <li key={`${source_name} ${holder} ${attack_id}`}>
                      {attack_id && attack_id !== group.attack_id ? (
                        <Link to={attackPath("group", attack_id, version)} className={LINK}>
                          {holder}
                        </Link>
                      ) : (
                        holder
                      )}{" "}
                      <span className="text-sm text-muted">by {source_name}</span>
                    </li>
                  ))}
                </ul>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Entry({ record, group, version }: Props & { record: ActorRecord }) {
  const { name, aliases, shared_names, groups, report_urls } = record;
  const others = groups.filter(({ attack_id }) => attack_id !== group.attack_id);
  // The source lists some names in several spellings.
  const listed = new Set([name, ...shared_names].map(fold));
  const further = aliases.filter((alias) => !listed.has(fold(alias)) && listed.add(fold(alias)));
  return (
    <li className="min-w-0 break-words rounded-xl border border-line px-5 py-4">
      <p className="font-medium">{name}</p>
      <p className="mt-1">
        {shared_names.length === 1 ? "Shared name" : "Shared names"}: {shared_names.join(", ")}
      </p>
      {further.length > 0 && (
        <p className="mt-1 text-muted">Its other names: {further.join(", ")}</p>
      )}
      {others.length > 0 && (
        <p className="mt-1">
          It also shares names with these ATT&amp;CK groups:{" "}
          {others.map((other, position) => (
            <span key={other.attack_id}>
              {position > 0 && ", "}
              <Link to={attackPath("group", other.attack_id, version)} className={LINK}>
                {other.name}
              </Link>
            </span>
          ))}
        </p>
      )}
      <p className="mt-3 text-sm text-muted">
        {CLASSIFICATIONS[record.classification]}{" "}
        <a href={record.source_url} rel="noreferrer" className={LINK}>
          {record.source_name}
        </a>
        .
      </p>
      {report_urls.length > 0 && (
        <details className="mt-1 text-sm">
          <summary className="text-link">{formatQuantity(report_urls.length, "report")}</summary>
          <p className="mt-2 text-muted">
            {report_urls.map((url, position) => (
              <span key={url}>
                {position > 0 && ", "}
                <Report url={url} />
              </span>
            ))}
          </p>
        </details>
      )}
    </li>
  );
}
