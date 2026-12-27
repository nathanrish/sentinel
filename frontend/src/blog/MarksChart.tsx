import type { Block, Mark } from "./model";

type Chart = Extract<Block, { type: "chart" }>;

/** Powers of ten that enclose all marks. */
function decades(marks: Mark[]): number[] {
  const exponents = marks.map(({ value }) => Math.log10(value));
  const first = Math.floor(Math.min(...exponents));
  const last = Math.ceil(Math.max(...exponents));
  return Array.from({ length: last - first + 1 }, (_, index) => first + index);
}

// British English shortens a million to "m", which reads as metres or minutes.
const compact = new Intl.NumberFormat("en-US", { notation: "compact" });

export function MarksChart({ chart }: { chart: Chart }) {
  return chart.scale === "linear" ? <Bars chart={chart} /> : <Dots chart={chart} />;
}

function Row({ mark, children }: { mark: Mark; children: React.ReactNode }) {
  return (
    <li>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <span className="text-muted">{mark.label}</span>
        <span className="tabular-nums">{mark.shown}</span>
      </div>
      {children}
    </li>
  );
}

function Bars({ chart: { marks, highest } }: { chart: Chart }) {
  const end = highest ?? Math.max(...marks.map(({ value }) => value));
  return (
    <ul className="grid gap-3.5">
      {marks.map((mark) => (
        <Row key={mark.label} mark={mark}>
          <div className="mt-1.5 h-3 rounded-sm bg-raised/60">
            <div
              className={`h-full rounded-r-sm ${mark.muted ? "bg-severity-none" : "bg-volume"}`}
              style={{ width: `${(mark.value / end) * 100}%` }}
            />
          </div>
        </Row>
      ))}
    </ul>
  );
}

function Dots({ chart: { marks } }: { chart: Chart }) {
  const ticks = decades(marks);
  const [first = 0] = ticks;
  const place = (exponent: number) => `${((exponent - first) / (ticks.length - 1)) * 100}%`;
  return (
    <div className="px-3">
      <ul className="grid gap-3.5">
        {marks.map((mark) => (
          <Row key={mark.label} mark={mark}>
            <div className="relative mt-1.5 h-4">
              <span className="absolute inset-x-0 top-1/2 h-px bg-line" />
              {ticks.map((tick) => (
                <span
                  key={tick}
                  className="absolute top-1 h-2 w-px bg-line"
                  style={{ left: place(tick) }}
                />
              ))}
              <span
                className="absolute top-1/2 size-3.5 -translate-1/2 rounded-full bg-volume ring-2 ring-panel"
                style={{ left: place(Math.log10(mark.value)) }}
              />
            </div>
          </Row>
        ))}
      </ul>
      <div aria-hidden="true" className="relative mt-1 h-5 text-xs text-muted">
        {ticks.map((tick) => (
          <span
            key={tick}
            className="absolute -translate-x-1/2 tabular-nums"
            style={{ left: place(tick) }}
          >
            {compact.format(10 ** tick)}
          </span>
        ))}
      </div>
    </div>
  );
}
