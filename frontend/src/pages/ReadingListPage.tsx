import { useQuery } from "@tanstack/react-query";
import { ShieldAlert } from "lucide-react";
import { Link, useSearchParams } from "react-router";
import { api, type ReadingList, type ReadingListDay, type ReadingListItem } from "../api/client";
import { AnalystsOnly } from "../components/AnalystsOnly";
import { Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { Score } from "../components/Score";
import { SourceNotice } from "../components/SourceNotice";
import { formatDate, formatQuantity, formatShare, formatTime } from "../format";
import { PastRecord } from "../reading/PastRecord";

export function ReadingListPage() {
  return (
    <>
      <h1 className="text-3xl font-semibold">Reading list</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        The new CVEs of each day that a model puts first, because they resemble those that CISA
        added to KEV within 30 days. Only their order counts. A CVE that is not on a list can still
        be dangerous.
      </p>
      <AnalystsOnly
        title="Only analysts can read this list"
        reason="It misses many of the CVEs that matter later, and it takes some knowledge to use it well."
      >
        <SourceNotice />
        <Lists />
      </AnalystsOnly>
    </>
  );
}

function Lists() {
  const query = useQuery({
    queryKey: ["reading-list"],
    queryFn: ({ signal }) => api.readingList(signal),
  });
  return (
    <QueryState query={query} loadingLabel="Loading the reading list…">
      {(list) => (
        <div className="grid gap-6">
          <PastRecord list={list} />
          <Days list={list} />
        </div>
      )}
    </QueryState>
  );
}

function Days({ list }: { list: ReadingList }) {
  const [search] = useSearchParams();
  const { days, missing } = list;
  const [newest] = days;
  if (!newest) {
    return (
      <Panel title="No list yet">
        <p className="max-w-prose text-muted">
          The first one is made after a day's CVEs have been collected and scored by EPSS.
        </p>
      </Panel>
    );
  }
  const shown = days.find(({ published_on }) => published_on === search.get("day")) ?? newest;
  return (
    <section aria-label="Lists by day" className="grid gap-4">
      <nav aria-label="Days">
        <ul className="flex flex-wrap gap-2">
          {days.map(({ published_on, items }) => (
            <li key={published_on}>
              <Link
                to={`?day=${published_on}`}
                replace
                preventScrollReset
                aria-current={published_on === shown.published_on ? "date" : undefined}
                className="field inline-block py-1.5 aria-[current]:border-link"
              >
                {formatDate(published_on)}
                <span className="block text-sm text-muted">
                  {formatQuantity(items.length, "CVE")}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {missing.length > 0 && (
        <ul className="grid max-w-prose gap-1 text-muted">
          {missing.map(({ published_on, reason }) => (
            <li key={published_on}>
              No list for {formatDate(published_on)}: {reason}
            </li>
          ))}
        </ul>
      )}
      <Day day={shown} list={list} />
    </section>
  );
}

function Day({ day, list }: { day: ReadingListDay; list: ReadingList }) {
  const { items, published, published_on, issued_at, model_version } = day;
  return (
    <Panel title={`Published on ${formatDate(published_on)}`}>
      <p className="max-w-prose text-muted">
        The first {formatShare(list.share)} of {formatQuantity(published, "new CVE")}, in the order
        to read them. Made {formatTime(issued_at)} by {model_version}.
        {model_version !== list.model_version &&
          " Another model serves by now, and the record above is not about this one."}
      </p>
      <ol className="mt-3">
        {items.map((item, index) => (
          <Item key={item.cve_id} item={item} place={index + 1} />
        ))}
      </ol>
    </Panel>
  );
}

function Item({ item, place }: { item: ReadingListItem; place: number }) {
  const { cve_id, vulnerability } = item;
  return (
    <li className="grid grid-cols-[2.5rem_minmax(0,1fr)] gap-y-2 border-t border-line py-3 first:border-t-0 md:grid-cols-[2.5rem_minmax(0,1fr)_11rem]">
      <span aria-hidden="true" className="text-lg text-muted tabular-nums">
        {place}
      </span>
      <div className="min-w-0">
        <h3 className="font-medium">
          {vulnerability ? (
            <Link to={`/vulnerabilities/${cve_id}`} className="text-link-underlined">
              {cve_id}
            </Link>
          ) : (
            cve_id
          )}
        </h3>
        {vulnerability ? (
          <>
            <p className="break-words">{vulnerability.name}</p>
            {vulnerability.products && (
              <p className="line-clamp-2 text-sm break-words text-muted">
                {vulnerability.products}
              </p>
            )}
            {vulnerability.kev?.listed && (
              <p className="mt-1 flex items-center gap-2 text-exploited">
                <ShieldAlert aria-hidden="true" className="size-4.5 shrink-0" />
                In KEV since {formatDate(vulnerability.kev.date_added)}
              </p>
            )}
            {vulnerability.rejected && <p className="mt-1 text-warning">Rejected since</p>}
          </>
        ) : (
          <p className="text-muted">Its record has not been collected yet.</p>
        )}
      </div>
      {vulnerability && (
        <div className="col-start-2 md:col-start-3">
          <Score score={vulnerability.score} />
        </div>
      )}
    </li>
  );
}
