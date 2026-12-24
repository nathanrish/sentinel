const dateFormat = new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "UTC" });
const timeFormat = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

export const UNKNOWN = "Unknown";

export function formatDate(value: string | null | undefined): string {
  return value ? dateFormat.format(new Date(value)) : UNKNOWN;
}

/** Format a share such as 0.8 as a percentage. */
export function formatShare(value: number | null | undefined): string {
  return value === null || value === undefined ? UNKNOWN : `${Math.round(value * 100)}%`;
}

/** Format a small probability without rounding it to an impossible 0% or a certain 100%. */
export function formatProbability(value: number): string {
  const percent = value * 100;
  if (percent > 99.9) {
    return "over 99.9%";
  }
  if (percent < 0.01) {
    return "under 0.01%";
  }
  return `${percent.toFixed(percent < 1 ? 2 : 1)}%`;
}

export function formatDecimal(value: number | null | undefined, digits = 1): string {
  return value === null || value === undefined ? UNKNOWN : value.toFixed(digits);
}

export function formatTime(value: string | null | undefined): string {
  return value ? `${timeFormat.format(new Date(value))} UTC` : UNKNOWN;
}

export function formatCount(value: number | null | undefined): string {
  return value === null || value === undefined ? UNKNOWN : value.toLocaleString("en-GB");
}

const shortDateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  timeZone: "UTC",
});
const monthFormat = new Intl.DateTimeFormat("en-GB", {
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** A day without its year, for axes whose period is stated elsewhere. */
export const formatShortDate = (value: string) => shortDateFormat.format(new Date(value));

export const formatMonth = (value: string) => monthFormat.format(new Date(value));

/** "1 CVE", "2 CVEs". */
export function formatQuantity(count: number, one: string, many = `${one}s`): string {
  return `${formatCount(count)} ${count === 1 ? one : many}`;
}
