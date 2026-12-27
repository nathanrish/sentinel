import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import {
  ApiError,
  type AttackDetail,
  type AttackEvidence,
  type AttackKind,
  type AttackLink,
  type AttackRelation,
  api,
} from "../api/client";
import { attackPath, CLASSIFICATIONS, KIND_LABELS, parseKind } from "../attack";
import { AttackNotice, ReleasePicker } from "../components/AttackRelease";
import { AttackText } from "../components/AttackText";
import { SoftwareCertificates } from "../components/Certificates";
import { RelationshipMap } from "../components/charts/RelationshipMap";
import { Fact } from "../components/Fact";
import { GroupNames } from "../components/GroupNames";
import { PageButtons } from "../components/PageButtons";
import { QueryState } from "../components/QueryState";
import { SourceNotice } from "../components/SourceNotice";
import { ExploitedWith } from "../components/TechniqueClaims";
import { formatCount, formatDate } from "../format";
import { graphPath } from "../graph/model";
import { NotFoundPage } from "./NotFoundPage";

const PAGE_SIZE = 25;
const LINK = "text-link-underlined";
const FIELD = "field";

export function AttackObjectPage() {
  const { kind: requestedKind, attackId = "" } = useParams();
  const kind = parseKind(requestedKind);
  return kind ? (
    <ObjectPage key={`${kind} ${attackId}`} kind={kind} attackId={attackId} />
  ) : (
    <NotFoundPage />
  );
}

function ObjectPage({ kind, attackId }: { kind: AttackKind; attackId: string }) {
  const [params, setParams] = useSearchParams();
  const version = params.get("version") ?? undefined;
  const query = useQuery({
    queryKey: ["attack-object", kind, attackId, version],
    queryFn: ({ signal }) => api.attackObject({ kind, attack_id: attackId }, version, signal),
    retry: (failures, error) => failures < 2 && !(error instanceof ApiError),
  });
  const list = new URLSearchParams({ kind, ...(version && { version }) });
  return (
    <>
      <SourceNotice />
      <div className="flex flex-wrap items-end justify-between gap-4">
        <Link to={`/attack?${list}`} className="text-link underline-offset-4 hover:underline">
          All {KIND_LABELS[kind].many.toLowerCase()}
        </Link>
        <ReleasePicker
          version={version}
          onChange={(value) => setParams(value ? { version: value } : {})}
        />
      </div>
      <div className="mt-4">
        <QueryState query={query} loadingLabel={`Loading ${attackId}…`}>
          {(detail) => (
            <>
              <Detail detail={detail} version={version} />
              {detail.kind === "group" && <GroupNames group={detail} version={version} />}
              {/* A tactic has techniques, which are listed above, and nothing else. */}
              {detail.kind !== "tactic" && <Relationships detail={detail} version={version} />}
              {detail.kind === "technique" && (
                <ExploitedWith attackId={detail.attack_id} version={version} />
              )}
              {detail.kind === "software" && <SoftwareCertificates attackId={detail.attack_id} />}
              <References references={detail.references} />
              <AttackNotice release={detail.release} />
            </>
          )}
        </QueryState>
      </div>
    </>
  );
}

interface SectionProps {
  detail: AttackDetail;
  version: string | undefined;
}

function Detail({ detail, version }: SectionProps) {
  return (
    <>
      <p className="text-muted tabular-nums">
        {KIND_LABELS[detail.kind].one} {detail.attack_id}
      </p>
      <h1 className="text-3xl font-semibold">{detail.name}</h1>
      {/* The graph has the newest release only, and no tactics. */}
      {detail.kind !== "tactic" && !version && (
        <Link
          to={graphPath({ type: detail.kind, key: detail.attack_id })}
          className={`mt-2 inline-block ${LINK}`}
        >
          Explore its links in the graph
        </Link>
      )}
      {(detail.revoked || detail.deprecated) && (
        <p className="mt-4 rounded-xl border border-warning/60 bg-panel px-4 py-3">
          {detail.revoked ? "MITRE revoked this entry." : "MITRE no longer maintains this entry."}
          {detail.replaced_by && (
            <>
              {" "}
              It was replaced by <Objects items={[detail.replaced_by]} version={version} /> (
              {detail.replaced_by.attack_id}).
            </>
          )}
        </p>
      )}
      <div className="mt-4">
        <AttackText text={detail.description || "MITRE gives no description."} version={version} />
      </div>
      <dl className="mt-6 grid gap-x-8 gap-y-5 panel p-5 sm:grid-cols-2 lg:grid-cols-3">
        {detail.parent && (
          <Fact label="Sub-technique of">
            <Objects items={[detail.parent]} version={version} />
          </Fact>
        )}
        {detail.tactics.length > 0 && (
          <Fact label="Tactics">
            <Objects items={detail.tactics} version={version} />
          </Fact>
        )}
        {detail.aliases.length > 0 && (
          <Fact label="Also known as">{detail.aliases.join(", ")}</Fact>
        )}
        {detail.platforms.length > 0 && (
          <Fact label="Platforms">{detail.platforms.join(", ")}</Fact>
        )}
        <Fact label="Last changed by MITRE">{formatDate(detail.updated_at)}</Fact>
        <Fact label="Official page">
          <a href={detail.url} rel="noreferrer" className={LINK}>
            attack.mitre.org
          </a>
        </Fact>
      </dl>
      {detail.techniques.length > 0 && (
        <section aria-labelledby="techniques" className="mt-10">
          <h2 id="techniques" className="text-xl font-semibold">
            {detail.kind === "tactic" ? "Techniques" : "Sub-techniques"}
          </h2>
          <p className="mt-2 max-w-3xl leading-relaxed">
            <Objects items={detail.techniques} version={version} />
          </p>
        </section>
      )}
    </>
  );
}

function Objects({ items, version }: { items: AttackLink[]; version: string | undefined }) {
  return items.map((item, position) => (
    <span key={item.attack_id}>
      {position > 0 && ", "}
      <Link to={attackPath(item.kind, item.attack_id, version)} className={LINK}>
        {item.name}
      </Link>
    </span>
  ));
}

function Relationships({ detail, version }: SectionProps) {
  const [chosen, setChosen] = useState<AttackKind>();
  const [page, setPage] = useState(1);
  const key = { kind: detail.kind, attack_id: detail.attack_id };
  // Another release may have no relationships of the chosen kind.
  const shown = detail.related.find(({ kind }) => kind === chosen) ?? detail.related[0];
  const related = shown?.kind ?? "technique";
  const request = { version, related, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE };
  const query = useQuery({
    queryKey: ["attack-relations", key, request],
    queryFn: ({ signal }) => api.attackRelations(key, request, signal),
    enabled: shown !== undefined,
    placeholderData: keepPreviousData,
  });
  return (
    <section aria-labelledby="relationships" className="mt-10">
      <h2 id="relationships" className="text-xl font-semibold">
        Relationships
      </h2>
      {shown ? (
        <>
          <p className="mt-1 text-muted">
            Each one is stated by its source, with the evidence given.
          </p>
          <label className="my-4 grid w-fit gap-1">
            <span className="text-sm text-muted">With</span>
            <select
              value={related}
              onChange={(event) => {
                setChosen(parseKind(event.target.value));
                setPage(1);
              }}
              className={FIELD}
            >
              {detail.related.map(({ kind, count }) => (
                <option key={kind} value={kind}>
                  {KIND_LABELS[kind].many} ({formatCount(count)})
                </option>
              ))}
            </select>
          </label>
          <QueryState query={query} loadingLabel="Loading relationships…">
            {(items) => (
              <>
                <RelationshipMap
                  subject={detail.name}
                  items={items}
                  total={shown.count}
                  version={version}
                />
                <ul aria-label="Relationships" className="mt-6 grid gap-4 *:min-w-0 *:break-words">
                  {items.map((item) => (
                    <Relation
                      key={`${item.type} ${item.direction} ${item.other.attack_id}`}
                      item={item}
                      subject={detail.name}
                      version={version}
                    />
                  ))}
                </ul>
              </>
            )}
          </QueryState>
          {shown.count > PAGE_SIZE && (
            <PageButtons page={page} hasMore={page * PAGE_SIZE < shown.count} onChange={setPage} />
          )}
        </>
      ) : (
        <p className="mt-2">No source states a relationship for this entry.</p>
      )}
    </section>
  );
}

const VERBS = { uses: "uses", mitigates: "mitigates", "attributed-to": "is attributed to" };

function Relation(props: { item: AttackRelation; subject: string; version: string | undefined }) {
  const { item, subject, version } = props;
  const other = <Objects items={[item.other]} version={version} />;
  return (
    <li className="rounded-xl border border-line p-4">
      <p className="font-medium">
        {item.direction === "outgoing" ? (
          <>
            {subject} {VERBS[item.type]} {other}
          </>
        ) : (
          <>
            {other} {VERBS[item.type]} {subject}
          </>
        )}
      </p>
      {item.description && (
        <div className="mt-1">
          <AttackText text={item.description} version={version} />
        </div>
      )}
      <p className="mt-2 text-sm text-muted">
        {CLASSIFICATIONS[item.classification]} {item.source_name}. Evidence:{" "}
        {item.evidence.map((report, position) => (
          <span key={report.url + report.name}>
            {position > 0 && ", "}
            <a href={report.url} title={report.citation} rel="noreferrer nofollow" className={LINK}>
              {report.name}
            </a>
          </span>
        ))}
      </p>
    </li>
  );
}

function References({ references }: { references: AttackEvidence[] }) {
  if (references.length === 0) {
    return null;
  }
  return (
    <details className="mt-10">
      <summary className="cursor-pointer text-xl font-semibold">
        Reports cited in the description ({references.length})
      </summary>
      <ul className="mt-3 grid gap-2">
        {references.map((report) => (
          <li key={report.url + report.name} className="max-w-3xl break-words">
            <a href={report.url} rel="noreferrer nofollow" className={LINK}>
              {report.name}
            </a>
            <span className="block text-sm text-muted">{report.citation}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}
