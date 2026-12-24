import type { ReactNode } from "react";
import { Link } from "react-router";
import type { ForecastOverview, Overview } from "../api/client";
import { SEVERITY_CLASSES } from "../colours";
import { formatCount, formatShare } from "../format";
import { DAY_MS, published } from "./data";

interface FigureProps {
  label: string;
  to: string;
  value: ReactNode;
  mark: string;
  children: ReactNode;
}

function Figure({ label, to, value, mark, children }: FigureProps) {
  return (
    <div className="flex flex-col">
      <dt className="flex items-center gap-2 text-muted">
        <span className={`size-2 rounded-full ${mark}`} />
        <Link to={to} className="underline-offset-4 hover:text-ink hover:underline">
          {label}
        </Link>
      </dt>
      <dd className="mt-1">
        <span className="figure block text-3xl 2xl:text-4xl">{value}</span>
        <span className="mt-1 block text-sm text-muted">{children}</span>
      </dd>
    </div>
  );
}

const NONE = <span className="text-xl text-muted">Not collected yet</span>;

/** The totals of the whole collection. Filters do not change them. */
export function Figures({
  overview,
  forecast,
}: {
  overview: Overview;
  forecast: ForecastOverview | undefined;
}) {
  const { severities, exploited, landscape, built_at } = overview;
  const total = severities.reduce((sum, { count }) => sum + count, 0);
  // The week in progress is not complete.
  const [before, last] = landscape.slice(-3, -1);
  const monthAgo = new Date(Date.parse(built_at) - 30 * DAY_MS).toISOString().slice(0, 10);
  const recent = exploited.filter(({ date_added }) => date_added >= monthAgo).length;
  const ransomware = exploited.filter((item) => item.ransomware_use === "known").length;
  const next = forecast?.next;
  return (
    <dl className="grid grid-cols-2 gap-x-8 gap-y-6 lg:grid-cols-5">
      <Figure
        label="CVEs on record"
        to="/vulnerabilities?scope=all"
        mark="bg-volume"
        value={total > 0 ? formatCount(total) : NONE}
      >
        CVE List, without rejected ones
      </Figure>
      <Figure
        label="Published last week"
        to="/vulnerabilities?scope=all"
        mark="bg-volume"
        value={last ? formatCount(published(last)) : NONE}
      >
        {before ? `${formatCount(published(before))} the week before` : "CVE List"}
      </Figure>
      <Figure
        label="Known exploited"
        to="/vulnerabilities"
        mark="bg-exploited"
        value={exploited.length > 0 ? formatCount(exploited.length) : NONE}
      >
        CISA KEV{exploited.length > 0 && `, ${formatCount(recent)} added in 30 days`}
      </Figure>
      <Figure
        label="Used by ransomware"
        to="/vulnerabilities?ransomware=known"
        mark="bg-exploited"
        value={exploited.length > 0 ? formatCount(ransomware) : NONE}
      >
        {exploited.length > 0
          ? `${formatShare(ransomware / exploited.length)} of KEV, where CISA knows of it`
          : "CISA KEV"}
      </Figure>
      <Figure
        label="Forecast for next week"
        to="/forecast"
        mark="bg-forecast"
        value={
          next ? (
            `${next.lower} to ${next.upper}`
          ) : (
            <span className="text-xl text-muted">No forecast</span>
          )
        }
      >
        {next
          ? `KEV additions, ${formatShare(next.interval_level)} range`
          : "Issued from current data only"}
      </Figure>
    </dl>
  );
}

/** How all CVEs divide by severity. */
export function SeverityBar({ overview }: { overview: Overview }) {
  const total = overview.severities.reduce((sum, { count }) => sum + count, 0);
  if (total === 0) {
    return null;
  }
  // "None" is a score of 0, which only a hundred or so CVEs have.
  return (
    <div className="mt-7">
      <div aria-hidden="true" className="flex h-2 gap-0.5">
        {overview.severities.map(({ severity, count }) => (
          <span
            key={severity}
            className={`rounded-full ${SEVERITY_CLASSES[severity ?? "unscored"].fill}`}
            style={{ flex: `${count} 0 0` }}
          />
        ))}
      </div>
      <ul className="mt-2.5 flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
        <li>All CVEs by main CVSS score:</li>
        {overview.severities.map(({ severity, count }) => (
          <li key={severity} className="flex items-center gap-2">
            <span
              className={`size-2 rounded-full ${SEVERITY_CLASSES[severity ?? "unscored"].fill}`}
            />
            <span className="inline-block first-letter:uppercase">{severity ?? "not scored"}</span>
            <span className="text-ink tabular-nums">{formatCount(count)}</span>
            {formatShare(count / total)}
          </li>
        ))}
      </ul>
    </div>
  );
}
