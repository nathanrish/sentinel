import { formatDate, formatMonth } from "../format";
import { sourceAnchor } from "./Cited";
import { KINDS, READ, type Source } from "./model";
import { SOURCES, type SourceId } from "./sources";

const formatDay = (date: string) =>
  date.length === "2026-12".length ? formatMonth(date) : formatDate(date);

export function SourceList({ order }: { order: SourceId[] }) {
  return (
    <ol className="mt-4 grid gap-3">
      {order.map((id, index) => (
        <Entry key={id} id={id} number={index + 1} source={SOURCES[id]} />
      ))}
    </ol>
  );
}

function Entry({ id, number, source }: { id: SourceId; number: number; source: Source }) {
  return (
    <li
      id={sourceAnchor(id)}
      data-testid="source"
      className="grid scroll-mt-6 grid-cols-[2rem_minmax(0,1fr)] rounded-lg border border-line bg-panel p-4 target:border-link target:bg-raised"
    >
      <span className="text-muted tabular-nums">{number}</span>
      <div>
        <a href={source.url} rel="noreferrer" className="text-link-underlined font-medium">
          {source.title}
        </a>
        <p className="mt-1 text-sm">
          {source.authors}. {source.venue}, {formatDay(source.date)}.
        </p>
        <p className="mt-2 flex flex-wrap gap-2 text-sm text-muted">
          <span className="rounded border border-line px-2 py-0.5">{KINDS[source.kind].label}</span>
          <span className="rounded border border-line px-2 py-0.5">{READ[source.read]}</span>
        </p>
      </div>
    </li>
  );
}
