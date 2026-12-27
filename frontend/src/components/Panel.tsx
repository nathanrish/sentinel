import { type ReactNode, useId, useState } from "react";

interface PanelProps {
  title: string;
  /** A control or link beside the title. */
  action?: ReactNode;
  className?: string;
  children: ReactNode;
}

export function Panel({ title, action, className = "", children }: PanelProps) {
  const id = useId();
  return (
    <section aria-labelledby={id} className={`panel flex min-w-0 flex-col p-5 ${className}`}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id={id} className="text-lg font-semibold">
          {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  );
}

export interface TableData {
  headings: string[];
  rows: (string | number)[][];
}

interface ChartPanelProps extends Omit<PanelProps, "action"> {
  /** What is counted, over which period, in which unit, and who says so. */
  basis: ReactNode;
  table: TableData;
  /** Why there is nothing to draw, if there is nothing. */
  empty?: string | false;
}

/** A chart with its basis and the same data as a table. */
export function ChartPanel({ basis, table, empty, children, ...panel }: ChartPanelProps) {
  const [asTable, setAsTable] = useState(false);
  if (empty) {
    return (
      <Panel {...panel}>
        <p className="my-auto py-8 text-muted">{empty}</p>
      </Panel>
    );
  }
  return (
    <Panel
      {...panel}
      action={<TableToggle title={panel.title} pressed={asTable} onChange={setAsTable} />}
    >
      <div className="flex min-h-0 grow flex-col">
        {asTable ? <DataTable title={panel.title} data={table} /> : children}
      </div>
      <p className="mt-4 text-sm text-muted">{basis}</p>
    </Panel>
  );
}

interface ToggleProps {
  title: string;
  pressed: boolean;
  onChange: (pressed: boolean) => void;
}

export function TableToggle({ title, pressed, onChange }: ToggleProps) {
  return (
    <button
      type="button"
      onClick={() => onChange(!pressed)}
      className="relative text-sm text-link underline-offset-4 hover:underline"
    >
      {pressed ? "Show chart" : "Show table"} <span className="sr-only">of {title}</span>
    </button>
  );
}

export function DataTable({ title, data }: { title: string; data: TableData }) {
  return (
    // biome-ignore lint/a11y/noNoninteractiveTabindex: a scrolling region has to be reachable by keyboard
    <section tabIndex={0} aria-label={`${title}, table`} className="max-h-96 overflow-auto">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-panel text-muted">
          <tr>
            {data.headings.map((heading) => (
              <th key={heading} scope="col" className="py-2 pr-4 font-medium">
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {data.rows.map((row, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: rows are never reordered while shown
            <tr key={index} className="border-t border-line">
              {row.map((cell, column) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: the columns never change order
                <td key={column} className="py-1.5 pr-4">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
