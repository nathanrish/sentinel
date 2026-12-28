import type { ReadingList, ReadingListRecord } from "../api/client";
import { ChartPanel } from "../components/Panel";
import { formatCount, formatDate, formatShare } from "../format";

const RESULT =
  "https://github.com/nathanrish/sentinel/blob/main/docs/research/kev-reading-list-result.md";

const LABELS = ["On such a list", "On an equally long list by EPSS", "On no such list"] as const;

const rowsOf = ({ listed, found, found_by_epss }: ReadingListRecord) => [
  { label: LABELS[0], count: found, fill: "bg-forecast" },
  { label: LABELS[1], count: found_by_epss, fill: "bg-muted" },
  { label: LABELS[2], count: listed - found, fill: "bg-exploited" },
];

/** What the lists are worth, which nobody can see from a list itself. */
export function PastRecord({ list }: { list: ReadingList }) {
  const { tested, live } = list;
  const records = [
    ...(tested ? [{ name: "Test on past months", record: tested }] : []),
    ...(live ? [{ name: "SENTINEL's own lists", record: live }] : []),
  ];
  return (
    <ChartPanel
      title="How much such lists find"
      empty={
        records.length === 0 &&
        "The model that makes these lists has no test on past months, and none of its lists is 30 days old. Nobody knows yet how good they are."
      }
      basis={
        <>
          CVEs that CISA added to KEV within 30 days of their publication. Most CVEs on a list are
          never added.{" "}
          <a href={RESULT} className="text-link-underlined">
            How far to trust the test
          </a>
        </>
      }
      table={{
        headings: ["Record", "Published", "Added to KEV", ...LABELS],
        rows: records.map(({ name, record }) => [
          name,
          period(record),
          formatCount(record.listed),
          ...rowsOf(record).map(({ count }) => formatCount(count)),
        ]),
      }}
    >
      <div className="grid gap-x-12 gap-y-8 lg:grid-cols-2">
        {records.map(({ name, record }) => (
          <Bars key={name} name={name} record={record} />
        ))}
        {!live && (
          <p className="max-w-prose self-center text-muted">
            SENTINEL's own lists have no result yet. It takes 30 days until a list can be compared
            with what CISA added.
          </p>
        )}
      </div>
    </ChartPanel>
  );
}

const period = ({ first_day, last_day }: ReadingListRecord) =>
  `${formatDate(first_day)} to ${formatDate(last_day)}`;

function Bars({ name, record }: { name: string; record: ReadingListRecord }) {
  const { listed } = record;
  return (
    <section aria-label={name}>
      <h3 className="font-medium">{name}</h3>
      <p className="text-sm text-muted">CVEs published {period(record)}</p>
      {listed === 0 ? (
        <p className="mt-3">CISA added none of them to KEV, so this says nothing yet.</p>
      ) : (
        <dl className="mt-4 grid gap-3">
          {rowsOf(record).map(({ label, count, fill }) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>
                <span className="tabular-nums">
                  {formatCount(count)} of {formatCount(listed)} ({formatShare(count / listed)})
                </span>
                <span aria-hidden="true" className="mt-1 block h-2.5 rounded bg-raised">
                  <span
                    className={`block h-full rounded ${fill}`}
                    style={{ width: `${(count / listed) * 100}%` }}
                  />
                </span>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
