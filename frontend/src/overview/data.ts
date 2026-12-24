import type { ExploitedCve, LandscapeWeek, Overview } from "../api/client";

export const DAY_MS = 86_400_000;

export type Period = "90d" | "12m" | "all";

export const PERIODS: Record<Period, { label: string; days: number | null }> = {
  "90d": { label: "90 days", days: 90 },
  "12m": { label: "12 months", days: 365 },
  all: { label: "All since 2021", days: null },
};

export interface OverviewFilters {
  period: Period;
  ransomwareOnly: boolean;
  vendor: string | null;
}

const isoDay = (time: number) => new Date(time).toISOString().slice(0, 10);

/** The first day of a period that ends when the overview was built. */
export function periodStart(period: Period, builtAt: string): string | null {
  const { days } = PERIODS[period];
  return days === null ? null : isoDay(Date.parse(builtAt) - days * DAY_MS);
}

export function filterExploited(overview: Overview, filters: OverviewFilters): ExploitedCve[] {
  const start = periodStart(filters.period, overview.built_at);
  return overview.exploited.filter(
    (item) =>
      (start === null || item.date_added >= start) &&
      (!filters.ransomwareOnly || item.ransomware_use === "known") &&
      (filters.vendor === null || item.vendor === filters.vendor),
  );
}

/** The Monday of the week that holds this day. */
export function weekStart(day: string): string {
  const time = Date.parse(day);
  return isoDay(time - ((new Date(time).getUTCDay() + 6) % 7) * DAY_MS);
}

export interface Bin {
  /** The first day. */
  start: string;
  known: number;
  unknown: number;
}

/** Count additions by week, or by month over a long period. Bins without any count as zero. */
export function binAdditions(items: ExploitedCve[], period: Period, builtAt: string): Bin[] {
  const monthly = period === "all";
  const startOf = (day: string) => (monthly ? `${day.slice(0, 7)}-01` : weekStart(day));
  const today = builtAt.slice(0, 10);
  const oldest = items.at(-1)?.date_added ?? today;
  const last = startOf(today);
  const bins = new Map<string, Bin>();
  let start = startOf(periodStart(period, builtAt) ?? oldest);
  while (start <= last) {
    bins.set(start, { start, known: 0, unknown: 0 });
    const next = new Date(start);
    if (monthly) {
      next.setUTCMonth(next.getUTCMonth() + 1);
    } else {
      next.setUTCDate(next.getUTCDate() + 7);
    }
    start = isoDay(next.getTime());
  }
  for (const item of items) {
    const bin = bins.get(startOf(item.date_added));
    if (bin) {
      bin[item.ransomware_use] += 1;
    }
  }
  return [...bins.values()];
}

export interface Group {
  name: string;
  count: number;
  ransomware: number;
}

/** Count entries by a name, the most frequent first. An entry may have several names. */
export function groupBy(
  items: ExploitedCve[],
  namesOf: (item: ExploitedCve) => readonly string[],
): Group[] {
  const groups = new Map<string, Group>();
  for (const item of items) {
    for (const name of namesOf(item)) {
      const group = groups.get(name) ?? { name, count: 0, ransomware: 0 };
      group.count += 1;
      group.ransomware += item.ransomware_use === "known" ? 1 : 0;
      groups.set(name, group);
    }
  }
  return [...groups.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
}

/** Score bands are half a point wide, and the last one includes 10. */
export const bandLabel = (band: number) =>
  `${(band / 2).toFixed(1)} to ${band === 19 ? "10" : (band / 2 + 0.4).toFixed(1)}`;

export interface Beacon {
  item: ExploitedCve;
  week: number;
  band: number;
}

export interface LandscapeModel {
  weeks: LandscapeWeek[];
  highest: number;
  /** Exploited CVEs that were published in these weeks and have a score. */
  beacons: Beacon[];
}

export function buildLandscape({ landscape, exploited }: Overview): LandscapeModel {
  const positions = new Map(landscape.map((week, index) => [week.week_start, index]));
  const beacons = exploited.flatMap((item) => {
    const week = item.published_on ? positions.get(weekStart(item.published_on)) : undefined;
    return week === undefined || item.cvss_score === null
      ? []
      : [{ item, week, band: Math.min(Math.floor(item.cvss_score * 2), 19) }];
  });
  const highest = Math.max(1, ...landscape.flatMap((week) => week.scored));
  return { weeks: landscape, highest, beacons };
}

export const published = (week: LandscapeWeek) =>
  week.scored.reduce((sum, count) => sum + count, week.unscored);
