import { useQuery } from "@tanstack/react-query";
import { TriangleAlert } from "lucide-react";
import { Link } from "react-router";
import { api, type Calibration, type Forecast, type ForecastOverview } from "../api/client";
import { isAnalyst, useSession } from "../api/session";
import { AdditionsChart, AdditionsLegend } from "../components/charts/AdditionsChart";
import { Distribution } from "../components/charts/Distribution";
import { binLabel, ReliabilityChart } from "../components/charts/ReliabilityChart";
import { Fact } from "../components/Fact";
import { ChartPanel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { SourceNotice } from "../components/SourceNotice";
import { Corrections } from "../forecast/Corrections";
import { result, week } from "../forecast/describe";
import { ForecastProof } from "../forecast/ForecastProof";
import {
  formatCount,
  formatDate,
  formatDecimal,
  formatQuantity,
  formatShare,
  formatTime,
} from "../format";
import { binAdditions, filterExploited } from "../overview/data";

export function ForecastPage() {
  const { data: session } = useSession();
  const query = useQuery({
    queryKey: ["forecast"],
    queryFn: ({ signal }) => api.forecast(signal),
  });
  return (
    <>
      <h1 className="text-3xl font-semibold">KEV forecast</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        How many CVEs CISA will add to its exploited vulnerabilities catalogue next week. This
        measures CISA's listing activity, not attacks.
      </p>
      {isAnalyst(session) && (
        <p className="mb-6 flex flex-wrap gap-x-6 gap-y-2">
          <Link to="/models" className="text-link-underlined">
            Models that forecast new CVEs within 30 days
          </Link>
          <Link to="/lab" className="text-link-underlined">
            Research lab
          </Link>
        </p>
      )}
      <SourceNotice />
      <QueryState query={query} loadingLabel="Loading the forecast…">
        {(overview) => (
          <div className="grid gap-10">
            <NextWeek overview={overview} />
            <History overview={overview} />
            <TrackRecord record={overview.track_record} />
            <Reliability calibration={overview.calibration} />
            <Earlier forecasts={overview.earlier} />
          </div>
        )}
      </QueryState>
    </>
  );
}

function NextWeek({ overview }: { overview: ForecastOverview }) {
  const { next, withheld, calibration } = overview;
  if (!next) {
    return (
      <section aria-label="Next week" className="panel p-6">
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
    <section aria-label="Next week" className="panel p-6">
      <h2 className="font-semibold">{week(next)}</h2>
      <div className="mt-3 grid items-end gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]">
        <div>
          <p className="figure text-5xl">
            {next.lower} to {next.upper} <span className="text-2xl">additions</span>
          </p>
          <p className="mt-4 text-muted">
            The model gives this range at least an {formatShare(next.interval_level)} chance of
            holding the result. It expects about {formatDecimal(next.expected, 0)}.
          </p>
          {calibration.status === "degraded" && (
            <p className="mt-4 flex items-start gap-2">
              <TriangleAlert aria-hidden="true" className="mt-1 size-4 shrink-0 text-warning" />
              <span>
                <strong className="text-warning">Less reliable than it claims:</strong> only{" "}
                {formatShare(calibration.coverage)} of the last {calibration.weeks} results were
                inside their range.
              </span>
            </p>
          )}
          <dl className="mt-6 grid gap-4 tabular-nums">
            <Fact label="Issued">{formatTime(next.issued_at)}</Fact>
            <Fact label="Uses data up to">{formatTime(next.data_cutoff)}</Fact>
            <Fact label="Model">{next.model_version}</Fact>
          </dl>
        </div>
        <Distribution forecast={next} />
      </div>
      <div className="mt-5">
        <ForecastProof forecast={next} />
      </div>
      <Corrections forecast={next} />
    </section>
  );
}

/** What was observed in the last year, with each forecast for the same weeks. */
function History({ overview }: { overview: ForecastOverview }) {
  const query = useQuery({ queryKey: ["overview"], queryFn: ({ signal }) => api.overview(signal) });
  if (!query.data) {
    return (
      <QueryState query={query} loadingLabel="Loading past weeks…">
        {() => null}
      </QueryState>
    );
  }
  const { built_at } = query.data;
  const filters = { period: "12m", ransomwareOnly: false, vendor: null } as const;
  const bins = binAdditions(filterExploited(query.data, filters), "12m", built_at);
  const forecasts = [...overview.earlier, ...(overview.next ? [overview.next] : [])];
  return (
    <ChartPanel
      title="Past weeks and forecasts"
      basis={`CISA KEV, CVEs added by week in the 12 months to ${formatDate(built_at)}. Bars are observed counts. Outlined ranges are forecasts by the model, locked before their week began.`}
      empty={query.data.exploited.length === 0 && "KEV has not been collected yet."}
      table={{
        headings: ["Week of", "Added", "Forecast range"],
        rows: bins
          .map(({ start, known, unknown }) => {
            const forecast = forecasts.find(({ week_start }) => week_start === start);
            return [
              formatDate(start),
              known + unknown,
              forecast ? `${forecast.lower} to ${forecast.upper}` : "None issued",
            ];
          })
          .reverse(),
      }}
    >
      <AdditionsLegend withForecast={forecasts.length > 0} />
      <AdditionsChart bins={bins} monthly={false} forecasts={forecasts} height={260} />
    </ChartPanel>
  );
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

function Reliability({ calibration }: { calibration: Calibration }) {
  const { bins, weeks_needed } = calibration;
  const scored = bins.reduce((sum, { weeks }) => sum + weeks, 0);
  return (
    <ChartPanel
      title="Reliability"
      basis="Every scored week, by the part of its forecast into which the result fell. 0–20% is the lowest fifth of what the model held possible. Reliable forecasts fill all parts about evenly. More on the right means that the model expects too few additions, and more on the left too many."
      empty={
        scored === 0 &&
        `This shows how results compare with their forecasts, once the first one is scored. It takes ${weeks_needed} scored weeks to judge the model.`
      }
      table={{
        headings: ["Part of the forecast", "Results"],
        rows: bins.map((bin) => [binLabel(bin), formatQuantity(bin.weeks, "week")]),
      }}
    >
      <p className="mb-5 max-w-prose">{verdict(calibration)}</p>
      <ReliabilityChart bins={bins} />
    </ChartPanel>
  );
}

function verdict({ status, weeks, weeks_needed, coverage, lowest_coverage }: Calibration): string {
  if (status === "too few weeks") {
    return `Only ${weeks} of the ${weeks_needed} weeks needed to judge the model are scored. Until then, an uneven chart can be chance.`;
  }
  const found = `${formatShare(coverage)} of the last ${weeks} results were inside their range.`;
  return status === "degraded"
    ? `${found} That is under the limit of ${formatShare(lowest_coverage)}, so the forecast is marked as less reliable. This can also happen by chance.`
    : `${found} The forecast is marked as less reliable if that falls under ${formatShare(lowest_coverage)}.`;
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
              {["Week", "Range", "Expected", "Actual", "Result", "Check it"].map((heading) => (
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
                <td className="py-2">
                  <ForecastProof forecast={forecast} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
