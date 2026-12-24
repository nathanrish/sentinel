import type { VulnerabilityDetail } from "../api/client";
import { formatDate, formatQuantity } from "../format";

const DAY_MS = 86_400_000;

interface Moment {
  label: string;
  day: string;
  mark: string;
}

function momentsOf({ published_at, kev, record }: VulnerabilityDetail): Moment[] {
  const moments: [string, string | null | undefined, string][] = [
    ["Published", published_at, "bg-volume"],
    ["Added to KEV", kev?.date_added, "bg-exploited"],
    ["US agency deadline", kev?.due_date, "bg-warning"],
    ["Record last changed", record?.updated_at, "bg-muted"],
    ["Removed from KEV", kev?.removed_at, "bg-muted"],
  ];
  return moments
    .flatMap(([label, value, mark]) => (value ? [{ label, day: value.slice(0, 10), mark }] : []))
    .sort((a, b) => a.day.localeCompare(b.day));
}

/** The dates of a CVE in order. The gaps are named, because their lengths differ too much to draw. */
export function Timeline({ detail }: { detail: VulnerabilityDetail }) {
  const moments = momentsOf(detail);
  if (moments.length < 2) {
    return null;
  }
  return (
    <section aria-label="Timeline" className="panel mt-4 p-5">
      <ol className="flex max-sm:flex-col max-sm:gap-4">
        {moments.map(({ label, day, mark }, index) => {
          const next = moments[index + 1];
          const gap = next && Math.round((Date.parse(next.day) - Date.parse(day)) / DAY_MS);
          return (
            <li key={label} className="relative sm:flex-1 sm:last:flex-none">
              <div className="flex h-5 items-center gap-2 sm:mb-2">
                <span className={`size-3 shrink-0 rounded-full ${mark}`} />
                {gap !== undefined && (
                  <span className="flex grow items-center gap-2 text-sm text-muted max-sm:hidden">
                    <span className="h-px grow bg-line" />
                    {gap === 0 ? "same day" : formatQuantity(gap, "day")}
                    <span className="h-px grow bg-line" />
                  </span>
                )}
              </div>
              <p className="pr-4 font-medium">{label}</p>
              <p className="pr-4 text-sm text-muted">{formatDate(day)}</p>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
