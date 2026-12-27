import type { QuantumDeadline } from "../api/client";
import { ChartPanel } from "../components/Panel";
import { formatDate } from "../format";

const YEAR = 365.25 * 24 * 3600 * 1000;

interface Props {
  deadlines: QuantumDeadline[];
  checkedOn: string;
  now?: Date;
}

/** How long there is until each deadline, on one scale of years. */
export function Deadlines({ deadlines, checkedOn, now = new Date() }: Props) {
  const last = Math.max(...deadlines.map(({ by }) => Date.parse(by)));
  const span = Math.max(last - now.getTime(), YEAR);
  const position = (time: number) => Math.min(Math.max((time - now.getTime()) / span, 0), 1) * 100;
  const years = Array.from(
    { length: new Date(last).getUTCFullYear() - now.getUTCFullYear() },
    (_, index) => now.getUTCFullYear() + index + 1,
  );
  return (
    <ChartPanel
      title="Deadlines"
      basis={`Each date is the authority's own, last checked on ${formatDate(checkedOn)}. A deadline applies only to those it names.`}
      empty={deadlines.length === 0 && "There are no deadlines yet."}
      table={{
        headings: ["By", "Deadline", "Applies to", "Authority", "Source"],
        rows: deadlines.map(({ by, statement, binds, authority, source }) => [
          formatDate(by),
          statement,
          binds,
          authority,
          source,
        ]),
      }}
    >
      <ol className="grid">
        {deadlines.map((deadline) => (
          <li
            key={deadline.id}
            className="grid gap-x-8 gap-y-3 border-t border-line py-4 first:border-t-0 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]"
          >
            <div>
              <h3 className="font-medium">{deadline.statement}</h3>
              <p className="mt-1 text-sm">Applies to: {deadline.binds}</p>
              <p className="mt-1 text-sm text-muted">
                {deadline.authority},{" "}
                <a href={deadline.url} className="text-link-underlined">
                  {deadline.source}
                </a>
              </p>
            </div>
            <TimeLeft
              by={deadline.by}
              now={now}
              end={position(Date.parse(deadline.by))}
              years={years.map((year) => ({ year, at: position(Date.UTC(year, 0, 1)) }))}
            />
          </li>
        ))}
      </ol>
    </ChartPanel>
  );
}

interface TimeLeftProps {
  by: string;
  now: Date;
  /** Where the deadline lies on the scale, in percent. */
  end: number;
  years: { year: number; at: number }[];
}

function TimeLeft({ by, now, end, years }: TimeLeftProps) {
  return (
    <div className="self-center">
      {/* The date stands over the end of its bar, or over the start of a short one. */}
      <p
        className={`mb-1 text-sm whitespace-nowrap tabular-nums ${end > 50 ? "text-right" : ""}`}
        style={end > 50 ? { width: `${end}%` } : undefined}
      >
        <span className="font-semibold">{formatDate(by)}</span>, {timeLeft(by, now)}
      </p>
      <div aria-hidden="true" className="relative h-5">
        {years.map(({ year, at }) => (
          <span key={year} className="absolute inset-y-0 w-px bg-line" style={{ left: `${at}%` }} />
        ))}
        <span
          className="absolute top-1 left-0 h-3 min-w-1 rounded-r bg-linear-to-r from-volume/25 to-volume"
          style={{ width: `${end}%` }}
        />
      </div>
      <div aria-hidden="true" className="relative h-4 text-sm text-muted">
        {years.map(({ year, at }) => (
          <span
            key={year}
            className="absolute -translate-x-1/2 max-sm:nth-[even]:hidden"
            style={{ left: `clamp(1rem, ${at}%, calc(100% - 1rem))` }}
          >
            {year}
          </span>
        ))}
      </div>
    </div>
  );
}

const DAY = 24 * 3600 * 1000;

/** "3 days left", "4 years left". The day of the deadline still counts. */
export function timeLeft(by: string, now: Date): string {
  const days = Math.ceil((Date.parse(by) + DAY - now.getTime()) / DAY) - 1;
  if (days < 0) {
    return "passed";
  }
  if (days === 0) {
    return "today";
  }
  if (days < 60) {
    return days === 1 ? "1 day left" : `${days} days left`;
  }
  return days < 730
    ? `${Math.floor(days / 30.44)} months left`
    : `${Math.floor(days / 365.25)} years left`;
}
