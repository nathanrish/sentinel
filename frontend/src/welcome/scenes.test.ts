import { describe, expect, it } from "vitest";
import { buildLandscape } from "../overview/data";
import { forecast, overview } from "../test/app";
import { buildShapes, type SceneData } from "./scenes";

const COUNT = 2000;
const data: SceneData = {
  sources: 6,
  exploited: 0.02,
  landscape: buildLandscape(overview),
  forecast,
};
const shapes = buildShapes(COUNT, data);
const DRAWINGS = ["sentinel", "find", "connect", "forecast", "prepare"] as const;

describe("the drawings of the front page", () => {
  it("[S7-06.2] marks the same share of points as there are exploited CVEs", () => {
    expect(shapes.marked).toBe(40);
  });

  it("[S7-06.2] puts more points where the forecast is likelier, and marks its range", () => {
    const { distribution, lower, upper } = forecast;
    const inRange = distribution
      .slice(lower, upper + 1)
      .reduce((sum, probability) => sum + probability, 0);
    const outside = shapes.outside.reduce((sum, value) => sum + value, 0) / COUNT;
    // The dust in the background counts as outside too.
    expect(1 - outside).toBeCloseTo(inRange * 0.84, 1);
  });

  it("[S7-06.3] has a place for every point without any data", () => {
    const empty = buildShapes(COUNT, { ...data, landscape: null, forecast: null });
    for (const name of DRAWINGS) {
      expect(shapes[name].every(Number.isFinite)).toBe(true);
      expect(empty[name].every(Number.isFinite)).toBe(true);
    }
  });
});
