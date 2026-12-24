import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { api, type Forecast, type ForecastOverview } from "../api/client";
import { QueryState } from "../components/QueryState";
import { SourceNotice } from "../components/SourceNotice";
import { formatCount, formatDate, formatDecimal, formatShare, formatTime } from "../format";

export function ForecastPage() {
  const query = useQuery({
    queryKey: ["forecast"],
    queryFn: ({ signal }) => api.forecast(signal),
  });
  return (
    <>
      <h1 className="text-2xl font-semibold">KEV forecast</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        How many CVEs CISA will add to its exploited vulnerabilities catalogue next week. This
        measures CISA's listing activity, not attacks.
      </p>
      <SourceNotice />
      <QueryState query={query} loadingLabel="Loading the forecast…">
        {(overview) => (
          <div className="grid gap-8">
            <NextWeek overview={overview} />
            <TrackRecord record={overview.track_record} />
            <Earlier forecasts={overview.earlier} />
          </div>
        )}
      </QueryState>
    </>
  );
}

function week(forecast: Forecast): string {
  return `${formatDate(forecast.week_start)} to ${formatDate(forecast.week_end)}`;
}

function NextWeek({ overview }: { overview: ForecastOverview }) {
  const { next, withheld } = overview;
  if (!next) {
    return (
      <section aria-label="Next week" className="rounded-lg border border-line bg-panel p-5">
        <h2 className="text-xl font-semibold">
          No forecast for the week of {formatDate(overview.next_week_start)}
        </h2>
        <p className="mt-2 text-muted">
          {withheld
            ? `${withheld.reason} A forecast is issued only from current data.`
            : "It is issued after the first collection of this week."}
        </p>
      </section>
    );
  }
  return (
    <section aria-label="Next week" className="rounded-lg border border-line bg-panel p-5">
      <h2 className="font-semibold">{week(next)}</h2>
      <p className="mt-2 text-3xl font-semibold tabular-nums">
        {next.lower} to {next.upper} additions
      </p>
      <p className="mt-2 text-muted">
        The model gives this range at least an {formatShare(next.interval_level)} chance of holding
        the result. It expects about {formatDecimal(next.expected, 0)}.
      </p>
      <dl className="mt-5 grid gap-4 sm:grid-cols-3">
        <Fact label="Issued">{formatTime(next.issued_at)}</Fact>
        <Fact label="Uses data up to">{formatTime(next.data_cutoff)}</Fact>
        <Fact label="Model">{next.model_version}</Fact>
      </dl>
      <Corrections forecast={next} />
    </section>
  );
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="mt-0.5 tabular-nums">{children}</dd>
    </div>
  );
}

function Corrections({ forecast }: { forecast: Forecast }) {
  return forecast.corrections.map((correction) => (
    <p key={correction.recorded_at} className="mt-2">
      <span className="font-semibold text-warning">
        Correction, {formatDate(correction.recorded_at)}:
      </span>{" "}
      {correction.explanation}
    </p>
  ));
}

function TrackRecord({ record }: { record: ForecastOverview["track_record"] }) {
  return (
    <section aria-label="Track record">
      <h2 className="text-xl font-semibold">Track record</h2>
      {record.small_sample && (
        <p className="mt-2">
          <span className="font-semibold text-warning">Small sample:</span>{" "}
          {record.scored === 0
            ? "no forecast has been scored yet, so there is no evidence of how well this works."
            : `only ${record.scored} scored so far, too few to judge the model.`}
        </p>
      )}
      {record.scored > 0 && (
        <dl className="mt-4 grid gap-4 sm:grid-cols-4">
          <Fact label="Forecasts scored">{formatCount(record.scored)}</Fact>
          <Fact label="Results inside the range">{formatShare(record.coverage)}</Fact>
          <Fact label="Average error, in additions">
            {formatDecimal(record.mean_absolute_error)}
          </Fact>
          <Fact label="Average log score, lower is better">
            {formatDecimal(record.log_score, 2)}
          </Fact>
        </dl>
      )}
    </section>
  );
}

function Earlier({ forecasts }: { forecasts: Forecast[] }) {
  if (forecasts.length === 0) {
    return null;
  }
  return (
    <section aria-label="Earlier forecasts">
      <h2 className="text-xl font-semibold">Earlier forecasts</h2>
      <p className="mt-2 text-muted">
        Each one was locked before its week began and cannot be changed.
      </p>
      <div className="mt-2 overflow-x-auto">
        <table className="w-full min-w-2xl text-left">
          <thead className="text-sm text-muted">
            <tr>
              {["Week", "Range", "Expected", "Actual", "Result"].map((heading) => (
                <th key={heading} scope="col" className="py-2 pr-6 font-medium">
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {forecasts.map((forecast) => (
              <tr key={forecast.id} className="border-t border-line align-top">
                <td className="py-2 pr-6">
                  {week(forecast)}
                  <Corrections forecast={forecast} />
                </td>
                <td className="py-2 pr-6">
                  {forecast.lower} to {forecast.upper}
                </td>
                <td className="py-2 pr-6">{formatDecimal(forecast.expected)}</td>
                <td className="py-2 pr-6">
                  {forecast.outcome ? formatCount(forecast.outcome.count) : "–"}
                </td>
                <td className="py-2 pr-6">{result(forecast)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function result({ outcome }: Forecast): string {
  if (!outcome) {
    return "Awaiting the result";
  }
  return outcome.within_interval ? "Inside the range" : "Outside the range";
}
