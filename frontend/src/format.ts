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

export function formatDecimal(value: number | null | undefined, digits = 1): string {
  return value === null || value === undefined ? UNKNOWN : value.toFixed(digits);
}

export function formatTime(value: string | null | undefined): string {
  return value ? `${timeFormat.format(new Date(value))} UTC` : UNKNOWN;
}

export function formatCount(value: number | null | undefined): string {
  return value === null || value === undefined ? UNKNOWN : value.toLocaleString("en-GB");
}
