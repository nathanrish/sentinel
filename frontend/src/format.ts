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

export function formatTime(value: string | null | undefined): string {
  return value ? `${timeFormat.format(new Date(value))} UTC` : UNKNOWN;
}

export function formatCount(value: number | null | undefined): string {
  return value === null || value === undefined ? UNKNOWN : value.toLocaleString("en-GB");
}
