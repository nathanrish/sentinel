import { Fragment } from "react";
import { parts } from "./model";
import { SOURCES, type SourceId } from "./sources";

export const sourceAnchor = (id: SourceId) => `source-${id}`;

/** Text whose citations are numbers that lead to the list of sources. */
export function Cited({ text, order }: { text: string; order: SourceId[] }) {
  return parts(text).map((part, index) =>
    "cite" in part ? (
      <sup
        // biome-ignore lint/suspicious/noArrayIndexKey: the text never changes
        key={index}
        className="ml-0.5 whitespace-nowrap text-xs"
      >
        <a
          href={`#${sourceAnchor(part.cite)}`}
          aria-label={`Source ${order.indexOf(part.cite) + 1}: ${SOURCES[part.cite].title}`}
          title={SOURCES[part.cite].title}
          className="rounded-sm bg-raised px-1 py-0.5 text-link tabular-nums hover:bg-line"
        >
          {order.indexOf(part.cite) + 1}
        </a>
      </sup>
    ) : (
      // biome-ignore lint/suspicious/noArrayIndexKey: the text never changes
      <Fragment key={index}>{part.text}</Fragment>
    ),
  );
}
