import { lazy, Suspense, useCallback, useMemo, useState } from "react";
import type { Overview } from "../api/client";
import { VOLUME_GRADIENT } from "../colours";
import { LandscapeMap } from "../components/charts/LandscapeMap";
import { DataTable } from "../components/Panel";
import { formatCount, formatDate, formatQuantity } from "../format";
import { bandLabel, buildLandscape } from "./data";

const Landscape3d = lazy(() => import("../components/charts/Landscape3d"));

const VIEWS = ["3D", "Flat", "Table"] as const;
type View = (typeof VIEWS)[number];

function supports3d(): boolean {
  try {
    return Boolean(document.createElement("canvas").getContext("webgl2"));
  } catch {
    return false;
  }
}

/** Every CVE published in the last year, by week and score, with the exploited ones on top. */
export function Landscape({ overview }: { overview: Overview }) {
  const model = useMemo(() => buildLandscape(overview), [overview]);
  const [can3d, setCan3d] = useState(supports3d);
  const [chosen, setChosen] = useState<View>("3D");
  const lose3d = useCallback(() => setCan3d(false), []);
  const views: readonly View[] = can3d ? VIEWS : VIEWS.filter((view) => view !== "3D");
  const view = views.includes(chosen) ? chosen : "Flat";
  const [first, last] = [model.weeks[0], model.weeks.at(-1)];

  if (!first || !last) {
    return (
      <p className="grid h-64 place-items-center text-muted">
        The CVE List has not been collected yet, so there is no landscape to draw.
      </p>
    );
  }
  const unscored = model.weeks.reduce((sum, week) => sum + week.unscored, 0);
  return (
    <section aria-labelledby="landscape">
      <div className="relative z-10 flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-xl">
          <h2 id="landscape" className="text-lg font-semibold">
            A year of disclosures
          </h2>
          <p className="mt-1 text-muted">
            Height is the number of CVEs published in a week with a given CVSS score. Pink marks are
            the ones CISA lists as exploited.
          </p>
        </div>
        <fieldset className="flex rounded-md border border-line bg-panel p-0.5">
          <legend className="sr-only">Landscape view</legend>
          {views.map((option) => (
            <label
              key={option}
              className="cursor-pointer rounded px-3 py-1 text-sm text-muted has-checked:bg-raised has-checked:text-ink has-focus-visible:outline-2 has-focus-visible:outline-link"
            >
              <input
                type="radio"
                name="landscape-view"
                className="sr-only"
                checked={view === option}
                onChange={() => setChosen(option)}
              />
              {option}
            </label>
          ))}
        </fieldset>
      </div>
      {view === "3D" && (
        <div className="-mx-5 -mt-6 h-80 sm:-mt-20 sm:h-[33rem] lg:-mx-8">
          <Suspense fallback={null}>
            <Landscape3d model={model} onUnavailable={lose3d} />
          </Suspense>
        </div>
      )}
      {view === "Flat" && (
        <div className="mt-6">
          <LandscapeMap model={model} height={380} />
        </div>
      )}
      {view === "Table" && (
        <div className="mt-6">
          <DataTable
            title="A year of disclosures"
            data={{
              headings: [
                "Week of",
                ...first.scored.map((_, band) => `CVSS ${bandLabel(band)}`),
                "Not scored",
                "Exploited",
              ],
              rows: model.weeks
                .map((week, index) => [
                  formatDate(week.week_start),
                  ...week.scored,
                  week.unscored,
                  model.beacons.filter((beacon) => beacon.week === index).length,
                ])
                .reverse(),
            }}
          />
        </div>
      )}
      <div className="relative mt-2 flex flex-wrap items-center justify-between gap-x-8 gap-y-2 text-sm text-muted">
        <p className="max-w-3xl">
          CVE List, main CVSS score of each CVE (from NVD where the list has none), weeks of{" "}
          {formatDate(first.week_start)} to {formatDate(last.week_start)}.{" "}
          {formatQuantity(unscored, "CVE")} without a score {unscored === 1 ? "is" : "are"} not
          drawn. Exploited CVEs from CISA KEV.
        </p>
        <span className="flex items-center gap-2">
          0
          <span className="h-2 w-28 rounded-full" style={{ background: VOLUME_GRADIENT }} />
          {formatCount(model.highest)} CVEs
        </span>
      </div>
    </section>
  );
}
