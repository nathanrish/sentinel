import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api, type Forecast, type Replay } from "../api/client";
import { AdditionsChart, AdditionsLegend } from "../components/charts/AdditionsChart";
import { ChartPanel, Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { Corrections } from "../forecast/Corrections";
import { result, week } from "../forecast/describe";
import { evidenceOf, replayOf } from "../forecast/ForecastProof";
import { formatCount, formatDate, formatQuantity, formatTime } from "../format";

export function ReplayPage() {
  const [search] = useSearchParams();
  const at = search.get("at");
  return (
    <>
      <p className="mb-2">
        <Link to="/forecast" className="text-link-underlined">
          KEV forecast
        </Link>
      </p>
      <h1 className="text-3xl font-semibold">Look back</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        What SENTINEL knew about KEV at a past moment, and what it had forecast by then. What became
        known later is left out.
      </p>
      <Moments key={at} at={at} />
      {at && <PastState at={at} />}
    </>
  );
}

/** Choose the moment: any minute, or one at which a forecast was issued. */
function Moments({ at }: { at: string | null }) {
  const [, setSearch] = useSearchParams();
  const [now] = useState(() => new Date().toISOString().slice(0, 16));
  const query = useQuery({ queryKey: ["forecast"], queryFn: ({ signal }) => api.forecast(signal) });
  const { next, earlier } = query.data ?? {};
  const forecasts = [...(next ? [next] : []), ...(earlier ?? [])].slice(0, 6);
  const moment = at ? new Date(at) : undefined;
  const chosen =
    moment && !Number.isNaN(moment.getTime()) ? moment.toISOString().slice(0, 16) : undefined;
  return (
    <section aria-label="Moment" className="panel mb-6 p-5">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          setSearch({ at: `${new FormData(event.currentTarget).get("at")}:00Z` });
        }}
        className="flex flex-wrap items-end gap-3"
      >
        <label className="grid gap-1">
          <span>Day and time, in UTC</span>
          <input
            type="datetime-local"
            name="at"
            required
            max={now}
            defaultValue={chosen}
            className="field scheme-dark"
          />
        </label>
        <button
          type="submit"
          className="rounded-md bg-volume px-4 py-2 font-semibold text-canvas hover:bg-link"
        >
          Look back
        </button>
      </form>
      {forecasts.length > 0 && (
        <>
          <h2 className="mt-5 text-sm text-muted">When a forecast was issued</h2>
          <ul className="mt-2 flex flex-wrap gap-2">
            {forecasts.map((forecast) => (
              <li key={forecast.id}>
                <Link
                  to={replayOf(forecast.issued_at)}
                  aria-current={forecast.issued_at === at ? "true" : undefined}
                  className="field inline-block py-1.5 aria-[current]:border-link"
                >
                  {formatTime(forecast.issued_at)}
                  <span className="block text-sm text-muted">
                    for the week of {formatDate(forecast.week_start)}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function PastState({ at }: { at: string }) {
  const query = useQuery({
    queryKey: ["replay", at],
    queryFn: ({ signal }) => api.replay(at, signal),
  });
  return (
    <QueryState query={query} loadingLabel="Looking back…">
      {(replay) => (
        <div className="grid gap-6">
          <h2 className="text-2xl font-semibold">As of {formatTime(replay.at)}</h2>
          {replay.sources.length === 0 ? (
            <p className="max-w-prose">
              SENTINEL had collected nothing by then. Its record begins with its first collection.
            </p>
          ) : (
            <>
              <Weeks replay={replay} />
              <Forecasts replay={replay} />
              <Sources replay={replay} />
            </>
          )}
        </div>
      )}
    </QueryState>
  );
}

function Weeks({ replay }: { replay: Replay }) {
  const { kev_weeks, kev_entries, forecasts } = replay;
  const byWeek = new Map(forecasts.map((forecast) => [forecast.week_start, forecast]));
  const range = (start: string) => {
    const forecast = byWeek.get(start);
    return forecast ? `${forecast.lower} to ${forecast.upper}` : "None issued";
  };
  const counted = new Set(kev_weeks.map(({ week_start }) => week_start));
  const ahead = forecasts.filter(({ week_start }) => !counted.has(week_start));
  return (
    <ChartPanel
      title="KEV as it was known then"
      basis={`CISA KEV as SENTINEL had recorded it, ${formatQuantity(kev_entries, "entry", "entries")} in all. Bars are CVEs added in each complete week. The week that was in progress then is left out. Outlined ranges are forecasts that had been issued.`}
      empty={kev_weeks.length === 0 && "KEV had not been collected yet."}
      table={{
        headings: ["Week of", "Added", "Forecast range"],
        rows: [
          ...ahead.map(({ week_start }) => [
            formatDate(week_start),
            "Not known then",
            range(week_start),
          ]),
          ...kev_weeks
            .map(({ week_start, count }) => [
              formatDate(week_start),
              formatCount(count),
              range(week_start),
            ])
            .reverse(),
        ],
      }}
    >
      <AdditionsLegend split={false} withForecast={forecasts.length > 0} />
      <AdditionsChart
        bins={kev_weeks.map(({ week_start, count }) => ({
          start: week_start,
          known: count,
          unknown: 0,
        }))}
        split={false}
        monthly={false}
        forecasts={forecasts}
        height={260}
      />
    </ChartPanel>
  );
}

function Forecasts({ replay }: { replay: Replay }) {
  const { forecasts, withheld } = replay;
  return (
    <Panel title="Forecasts issued by then">
      {forecasts.length === 0 && <p className="text-muted">None had been issued.</p>}
      <ul>
        {forecasts.map((forecast) => (
          <IssuedForecast key={forecast.id} forecast={forecast} />
        ))}
      </ul>
      {withheld.map(({ week_start, model_version, recorded_at, reason }) => (
        <p key={`${week_start} ${model_version}`} className="mt-3 max-w-prose text-muted">
          Withheld for the week of {formatDate(week_start)}, {formatTime(recorded_at)}: {reason}
        </p>
      ))}
    </Panel>
  );
}

function IssuedForecast({ forecast }: { forecast: Forecast }) {
  const { outcome } = forecast;
  return (
    <li className="flex flex-wrap items-start justify-between gap-x-8 gap-y-2 border-t border-line py-3 first:border-t-0">
      <div>
        <h3 className="font-medium">
          {week(forecast)}: {forecast.lower} to {forecast.upper} additions
        </h3>
        <p className="text-sm text-muted">Issued {formatTime(forecast.issued_at)}</p>
        <p className="mt-1">
          {outcome
            ? `${formatCount(outcome.count)} were added. ${result(forecast)}.`
            : "The result was not known then."}
        </p>
        <Corrections forecast={forecast} />
      </div>
      <Link to={evidenceOf(forecast)} className="text-link-underlined">
        File behind it <span className="sr-only">for {week(forecast)}</span>
      </Link>
    </li>
  );
}

function Sources({ replay }: { replay: Replay }) {
  return (
    <Panel title="Newest collection of each source by then">
      <ul className="grid gap-x-8 gap-y-4 md:grid-cols-2">
        {replay.sources.map(({ id, name, retrieved_at, source_version, snapshot_sha256 }) => (
          <li key={id} className="min-w-0">
            <h3 className="font-medium">{name}</h3>
            <p className="text-sm break-words text-muted">
              {formatTime(retrieved_at)}
              {source_version && `, version ${source_version}`}
            </p>
            {snapshot_sha256 && (
              <p className="text-sm break-all text-muted">SHA-256 {snapshot_sha256}</p>
            )}
          </li>
        ))}
      </ul>
      <p className="mt-5 max-w-prose">
        CVE records, EPSS scores and ATT&CK cannot be shown as they were, because their newest state
        replaces the earlier one. Of these, only the time of the collection is known.
      </p>
    </Panel>
  );
}
