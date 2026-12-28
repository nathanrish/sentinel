import { useQuery } from "@tanstack/react-query";
import { ArrowDown, Pause, Play } from "lucide-react";
import { lazy, type ReactNode, Suspense, useCallback, useMemo, useRef, useState } from "react";
import { Link, Navigate, useLocation } from "react-router";
import { api, type ForecastOverview, type Overview, type SourceStatus } from "../api/client";
import { Logo } from "../components/Logo";
import { formatCount, formatShare } from "../format";
import { buildLandscape } from "../overview/data";
import type { SceneData } from "../welcome/scenes";

const PointField = lazy(() => import("../welcome/PointField"));

const REPOSITORY = "https://github.com/nathanrish/sentinel";
const COMMAND_CENTER = "/command-center";

/** About the share in December 2026. It only sets how many points are pink until the data is here. */
const TYPICAL_SHARE = 0.0034;

function supports3d(): boolean {
  try {
    return Boolean(document.createElement("canvas").getContext("webgl2"));
  } catch {
    return false;
  }
}

const wantsLessMotion = () =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

/** The command center had this address before, so a filter in it still belongs there. */
export function WelcomePage() {
  const { search } = useLocation();
  return search ? <Navigate to={`${COMMAND_CENTER}${search}`} replace /> : <Welcome />;
}

function Welcome() {
  const overview = useQuery({
    queryKey: ["overview"],
    queryFn: ({ signal }) => api.overview(signal),
  }).data;
  const forecast = useQuery({
    queryKey: ["forecast"],
    queryFn: ({ signal }) => api.forecast(signal),
  }).data;
  const sources = useQuery({
    queryKey: ["sources"],
    queryFn: ({ signal }) => api.sources(signal),
  }).data;
  const [still] = useState(wantsLessMotion);
  const [paused, setPaused] = useState(still);
  const [can3d, setCan3d] = useState(supports3d);
  const lose3d = useCallback(() => setCan3d(false), []);
  const story = useRef<HTMLElement>(null);
  const MotionIcon = paused ? Play : Pause;
  const data = useSceneData(overview, forecast, sources);

  // Each part of the page belongs to one scene, which is complete when the part is in the middle.
  const readScene = useCallback(() => {
    const parts = [...(story.current?.children ?? [])].map((part) => part.getBoundingClientRect());
    const middle = window.innerHeight / 2;
    const centres = parts.map(({ top, height }) => top + height / 2 - middle);
    const next = centres.findIndex((centre) => centre > 0);
    if (next <= 0) {
      return next === 0 ? 0 : centres.length - 1;
    }
    const [from, to] = [centres[next - 1] ?? 0, centres[next] ?? 1];
    const share = -from / (to - from);
    // A scene rests while its text is read, and changes on the way to the next one.
    return next - 1 + Math.min(Math.max((share - 0.22) / 0.56, 0), 1);
  }, []);

  return (
    <div className="relative">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:m-2 focus:rounded focus:bg-raised focus:p-2"
      >
        Skip to content
      </a>
      <div className="fixed inset-0 bg-[radial-gradient(ellipse_at_70%_45%,var(--color-panel),var(--color-canvas)_65%)]">
        {can3d ? (
          <Suspense fallback={null}>
            <PointField
              data={data}
              paused={paused}
              still={still}
              readScene={readScene}
              onUnavailable={lose3d}
            />
            <div className="absolute inset-y-0 left-0 w-1/2 bg-linear-to-r from-canvas/85 to-transparent max-lg:hidden" />
          </Suspense>
        ) : (
          <Logo className="absolute top-1/2 right-[8vw] w-[34vw] -translate-y-1/2 opacity-60 max-lg:top-[26%] max-lg:right-1/2 max-lg:w-48 max-lg:translate-x-1/2" />
        )}
      </div>
      <header className="fixed inset-x-0 top-0 z-20 flex items-center justify-between gap-4 bg-linear-to-b from-canvas from-65% to-transparent px-5 pt-4 pb-8 lg:px-10 lg:pt-6">
        <span className="flex items-center gap-2.5 text-xl font-semibold [font-stretch:125%]">
          <Logo className="size-8" />
          SENTINEL
        </span>
        <nav aria-label="Main" className="flex items-center gap-3 sm:gap-6">
          {can3d && !still && (
            <button
              type="button"
              onClick={() => setPaused(!paused)}
              className="flex items-center gap-2 py-2 text-muted hover:text-ink"
            >
              <MotionIcon aria-hidden="true" className="size-4.5" />
              <span className="max-sm:sr-only">{paused ? "Play motion" : "Pause motion"}</span>
            </button>
          )}
          <Link
            to="/blog"
            className="text-muted underline-offset-4 hover:text-ink hover:underline max-sm:hidden"
          >
            Blog
          </Link>
          <a
            href={REPOSITORY}
            className="text-muted underline-offset-4 hover:text-ink hover:underline max-sm:hidden"
          >
            Source code
          </a>
          <Link to={COMMAND_CENTER} className="field bg-raised font-medium">
            Command center
          </Link>
        </nav>
      </header>
      <main id="main" ref={story} tabIndex={-1} className="relative z-10 outline-none">
        <Opening />
        <Collect overview={overview} sources={sources} />
        <Find overview={overview} />
        <Connect />
        <Forecast forecast={forecast} />
        <Prepare />
        <Enter />
      </main>
      <footer className="relative z-10 bg-canvas px-5 py-6 text-sm text-muted lg:px-10">
        This product uses data from the NVD API but is not endorsed or certified by the NVD.
      </footer>
    </div>
  );
}

const countOf = (overview: Overview | undefined) =>
  overview?.severities.reduce((sum, { count }) => sum + count, 0) ?? 0;

/** The shapes follow the collected data. Without it, the points still form every drawing. */
function useSceneData(
  overview: Overview | undefined,
  forecast: ForecastOverview | undefined,
  sources: SourceStatus[] | undefined,
): SceneData {
  return useMemo(() => {
    const total = countOf(overview);
    return {
      sources: sources?.length || 6,
      exploited: overview && total > 0 ? overview.exploited.length / total : TYPICAL_SHARE,
      landscape: overview && overview.landscape.length > 0 ? buildLandscape(overview) : null,
      forecast: forecast?.next ?? null,
    };
  }, [overview, forecast, sources]);
}

interface PartProps {
  title: ReactNode;
  children: ReactNode;
  /** What the points show, so that a drawing is never taken for data or the other way round. */
  drawing: string;
}

/** One step of the story. The points show the same thing beside it. */
function Part({ title, children, drawing }: PartProps) {
  return (
    <section className="flex min-h-[150svh] items-center px-5 lg:px-10">
      <div className="welcome-text w-full max-w-xl max-lg:mt-[38svh] max-lg:rounded-xl max-lg:bg-canvas/80 max-lg:p-5">
        <h2 className="figure text-3xl leading-tight text-balance lg:text-5xl">{title}</h2>
        <div className="mt-5 grid max-w-[34rem] gap-3 text-lg">{children}</div>
        <p className="mt-6 max-w-[30rem] text-sm text-muted">{drawing}</p>
      </div>
    </section>
  );
}

function Opening() {
  return (
    <section className="flex min-h-svh items-center px-5 lg:px-10">
      <div className="max-w-2xl max-lg:mt-[44svh] max-lg:pb-20">
        <h1 className="figure text-4xl leading-[1.08] text-balance sm:text-5xl lg:text-7xl">
          Thousands of new flaws. See the few that attackers use.
        </h1>
        <p className="mt-6 max-w-[36rem] text-lg text-muted lg:text-xl">
          SENTINEL reads the public record of software vulnerabilities every day, marks the ones
          known to be exploited, and forecasts how many will follow.
        </p>
        <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-4">
          <EnterLink />
          <a
            href="#how"
            className="flex items-center gap-2 text-link underline-offset-4 hover:underline"
          >
            How it works
            <ArrowDown aria-hidden="true" className="size-4" />
          </a>
        </div>
      </div>
    </section>
  );
}

function EnterLink() {
  return (
    <Link
      to={COMMAND_CENTER}
      className="rounded-md bg-volume px-5 py-3 text-lg font-semibold text-canvas hover:bg-link"
    >
      Open the command center
    </Link>
  );
}

function Collect({
  overview,
  sources,
}: {
  overview: Overview | undefined;
  sources: SourceStatus[] | undefined;
}) {
  const total = countOf(overview);
  return (
    <div id="how">
      <Part
        title={
          total > 0
            ? `${formatCount(total)} vulnerabilities on record`
            : "It reads the public record"
        }
        drawing="Each arm of the current stands for one source."
      >
        <p>
          SENTINEL collects what public sources publish, and keeps the source and time of each
          record.
        </p>
        {sources && sources.length > 0 && (
          <ul
            aria-label="Sources"
            className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted lg:text-base"
          >
            {sources.map(({ id, name }) => (
              <li key={id}>{name}</li>
            ))}
          </ul>
        )}
      </Part>
    </div>
  );
}

function Find({ overview }: { overview: Overview | undefined }) {
  const total = countOf(overview);
  const exploited = overview?.exploited.length ?? 0;
  const known = total > 0 && exploited > 0;
  return (
    <Part
      title={
        known ? (
          <>
            <span className="text-exploited">{formatCount(exploited)}</span> of them are known to be
            exploited
          </>
        ) : (
          "It finds the few that are exploited"
        )
      }
      drawing={
        known
          ? `The terrain shows last year's vulnerabilities by week and severity. About 1 point in ${formatCount(Math.round(total / exploited))} is pink, the same share as on record.`
          : "Pink points stand for exploited vulnerabilities."
      }
    >
      <p>
        CISA, the cyber security agency of the United States, lists vulnerabilities that attackers
        have used. SENTINEL sets that list against everything on record, with severity and the
        chance of exploitation beside it.
      </p>
    </Part>
  );
}

function Connect() {
  return (
    <Part
      title="It connects flaws, techniques and attackers"
      drawing="This network is a picture of the idea and shows no real links."
    >
      <p>
        Follow a vulnerability to its products, to the techniques that use it and to the groups that
        use those techniques. Each link says who claims it.
      </p>
      <p>
        <Link to="/graph" className="text-link-underlined">
          Explore the graph
        </Link>
      </p>
    </Part>
  );
}

function Forecast({ forecast }: { forecast: ForecastOverview | undefined }) {
  const next = forecast?.next;
  return (
    <Part
      title={
        next ? (
          <>
            <span className="text-forecast">
              {next.lower} to {next.upper}
            </span>{" "}
            more expected next week
          </>
        ) : (
          "It forecasts, and keeps score"
        )
      }
      drawing={
        next
          ? "Each column is a number of additions, and the more points it has, the more likely it is. The bright ones are inside the range."
          : "The columns appear as soon as there is a forecast."
      }
    >
      <p>
        {next
          ? `That is how many vulnerabilities CISA may add to its list, with a chance of at least ${formatShare(next.interval_level)}. `
          : ""}
        SENTINEL saves each forecast before the week begins and later compares it with what
        happened.
      </p>
      <p>
        <Link to="/forecast" className="text-link-underlined">
          See the forecast and its record
        </Link>
      </p>
    </Part>
  );
}

function Prepare() {
  return (
    <Part
      title="It helps you prepare"
      drawing="The shield is a picture. Scenarios and exercises use made-up numbers and say so."
    >
      <p>
        Compare which defences help most for a budget, and talk an intrusion through with your team
        before one happens.
      </p>
      <p className="flex flex-wrap gap-x-6 gap-y-2">
        <Link to="/scenarios" className="text-link-underlined">
          Compare defences
        </Link>
        <Link to="/exercises" className="text-link-underlined">
          Play an exercise
        </Link>
      </p>
    </Part>
  );
}

function Enter() {
  return (
    <section className="flex min-h-svh flex-col items-center justify-end px-5 pb-[14svh] text-center">
      <h2 className="figure text-4xl text-balance lg:text-6xl">See what is exploited today</h2>
      <p className="mt-4 max-w-[34rem] text-lg text-muted">
        SENTINEL is free, open source and for defensive use only. You need no account to read it.
      </p>
      <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-4">
        <EnterLink />
        <Link to="/blog" className="text-link underline-offset-4 hover:underline">
          Read the research blog
        </Link>
      </div>
    </section>
  );
}
