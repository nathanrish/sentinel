import { Scale } from "lucide-react";
import { ChartPanel } from "../components/Panel";
import { Cited } from "./Cited";
import { MarksChart } from "./MarksChart";
import type { Block } from "./model";
import type { SourceId } from "./sources";

export function BlockView({ block, order }: { block: Block; order: SourceId[] }) {
  switch (block.type) {
    case "heading":
      return <h2 className="mt-5 text-2xl font-semibold">{block.text}</h2>;
    case "text":
      return (
        <p>
          <Cited text={block.text} order={order} />
        </p>
      );
    case "list":
      return (
        <ul className="grid list-disc gap-2.5 pl-5 marker:text-volume">
          {block.items.map((item) => (
            <li key={item} className="pl-1">
              <Cited text={item} order={order} />
            </li>
          ))}
        </ul>
      );
    case "table":
      return (
        <section
          // biome-ignore lint/a11y/noNoninteractiveTabindex: a scrolling region has to be reachable by keyboard
          tabIndex={0}
          aria-label={block.caption}
          className="panel overflow-x-auto px-5 py-3"
        >
          <table className="w-full min-w-lg text-left text-base">
            <caption className="pb-2 text-left font-semibold">{block.caption}</caption>
            <thead className="text-sm text-muted">
              <tr>
                {block.headings.map((heading) =>
                  heading ? (
                    <th key={heading} scope="col" className="py-2 pr-5 font-medium">
                      {heading}
                    </th>
                  ) : (
                    <td key="none" />
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {block.rows.map(([name = "", ...cells]) => (
                <tr key={name} className="border-t border-line align-top">
                  <th scope="row" className="py-2.5 pr-5 font-medium">
                    {name}
                  </th>
                  {cells.map((cell) => (
                    <td key={cell} className="py-2.5 pr-5">
                      <Cited text={cell} order={order} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      );
    case "chart":
      return (
        <ChartPanel
          className="my-2 text-base"
          title={block.title}
          basis={<Cited text={block.basis} order={order} />}
          table={{
            headings: ["", block.valueHeading],
            rows: block.marks.map(({ label, shown }) => [label, shown]),
          }}
        >
          <MarksChart chart={block} />
        </ChartPanel>
      );
    case "reading":
      return (
        <section
          aria-label="Our reading"
          className="mt-5 rounded-xl border border-volume/50 bg-raised/40 p-5"
        >
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Scale aria-hidden="true" className="size-5 text-volume" />
            Our reading
          </h2>
          <p className="mt-2">
            <Cited text={block.text} order={order} />
          </p>
        </section>
      );
  }
}
