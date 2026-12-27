import type { Severity } from "./api/client";

/** The colours of styles.css, for canvas and WebGL, which cannot read CSS classes. */
export const COLOURS = {
  canvas: "#060818",
  line: "#232a5e",
  muted: "#a9b0d8",
  volume: "#8f7bff",
  exploited: "#f0529c",
  forecast: "#22a7d0",
  scenario: "#4ca64a",
} as const;

type Rgb = [number, number, number];

// From few to many. Lightness rises all the way, so the order survives without colour vision.
const VOLUME_STOPS: Rgb[] = [
  [15, 20, 62],
  [48, 48, 156],
  [116, 92, 246],
  [190, 172, 255],
  [255, 255, 255],
];
const EXPLOITED_STOPS: Rgb[] = [
  [66, 30, 96],
  [138, 38, 112],
  [206, 58, 136],
  [250, 130, 186],
];

function mix(stops: Rgb[], share: number): Rgb {
  const position = Math.min(Math.max(share, 0), 1) * (stops.length - 1);
  const index = Math.min(Math.floor(position), stops.length - 2);
  const from = stops[index] as Rgb;
  const to = stops[index + 1] as Rgb;
  return from.map((value, channel) =>
    Math.round(value + ((to[channel] as number) - value) * (position - index)),
  ) as Rgb;
}

const css = (colour: Rgb) => `rgb(${colour.join(" ")})`;

export const volumeRgb = (share: number) => mix(VOLUME_STOPS, share);
export const volumeColour = (share: number) => css(volumeRgb(share));
export const exploitedColour = (share: number) => css(mix(EXPLOITED_STOPS, share));

export const VOLUME_GRADIENT = `linear-gradient(to right, ${VOLUME_STOPS.map(css).join(", ")})`;
export const EXPLOITED_GRADIENT = `linear-gradient(to right, ${EXPLOITED_STOPS.map(css).join(", ")})`;

export const SEVERITY_CLASSES: Record<Severity | "unscored", { fill: string; stroke: string }> = {
  critical: { fill: "bg-severity-critical", stroke: "stroke-severity-critical" },
  high: { fill: "bg-severity-high", stroke: "stroke-severity-high" },
  medium: { fill: "bg-severity-medium", stroke: "stroke-severity-medium" },
  low: { fill: "bg-severity-low", stroke: "stroke-severity-low" },
  none: { fill: "bg-severity-none", stroke: "stroke-severity-none" },
  unscored: { fill: "bg-line", stroke: "stroke-line" },
};
