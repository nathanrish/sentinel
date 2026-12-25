import { Link } from "react-router";
import type { GraphNode, GraphStatement } from "../api/client";
import { CLASSIFICATIONS } from "../attack";
import { AttackText } from "../components/AttackText";
import { formatDate } from "../format";
import {
  BASES,
  BASIS_LABELS,
  basisOf,
  describeLink,
  type Edge,
  type Graph,
  graphPath,
  idOf,
  labelOf,
  NODE_TYPES,
  pageOf,
} from "./model";
import { LINE_STYLES, NODE_STYLES } from "./styles";

const LINK = "text-link-underlined";

export interface Exploration {
  isOpen: (node: GraphNode) => boolean;
  toggle: (node: GraphNode) => void;
}

/** What the sources say about the selected link, and where to go from it. */
export function SelectedEdge({ edge, exploration }: { edge: Edge; exploration: Exploration }) {
  return (
    <section aria-labelledby="selected-link">
      <h2 id="selected-link" className="font-semibold">
        Selected link
      </h2>
      <Evidence edge={edge} />
      <div className="mt-5 border-t border-line pt-4">
        <p className="text-sm text-muted">
          {NODE_TYPES[edge.to.type].one}
          {edge.to.type !== "vendor" && edge.to.type !== "product" && ` ${edge.to.key}`}
        </p>
        <p className="mt-0.5 break-words font-medium">{edge.to.name}</p>
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2">
          <Actions node={edge.to} exploration={exploration} />
        </div>
      </div>
    </section>
  );
}

function Actions({ node, exploration }: { node: GraphNode; exploration: Exploration }) {
  const page = pageOf(node);
  return (
    <>
      <button type="button" onClick={() => exploration.toggle(node)} className="field py-1.5">
        {exploration.isOpen(node) ? "Hide" : "Show"} its links{" "}
        <span className="sr-only">({labelOf(node)})</span>
      </button>
      <Link to={graphPath(node)} className={LINK}>
        Start here <span className="sr-only">({labelOf(node)})</span>
      </Link>
      {page && (
        <Link to={page} className={LINK}>
          Open page <span className="sr-only">({labelOf(node)})</span>
        </Link>
      )}
    </>
  );
}

function Evidence({ edge }: { edge: Edge }) {
  return edge.links.map((link) => (
    <div key={`${link.relation} ${link.direction}`} className="mt-3">
      <p className="break-words">{describeLink(edge.from, link)}.</p>
      {link.statements.length > 0 ? (
        <ul className="mt-2 grid gap-3">
          {link.statements.map((statement) => (
            <li key={JSON.stringify(statement)} className="border-l-2 border-line pl-3">
              <Statement statement={statement} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 text-sm text-muted">
          This follows from how the sources name the product.
        </p>
      )}
    </div>
  ));
}

function Statement({ statement }: { statement: GraphStatement }) {
  const { source_name, classification, text, evidence, known_since } = statement;
  return (
    <>
      {text && <AttackText text={text} version={undefined} />}
      <p className="mt-1 break-words text-sm text-muted">
        {CLASSIFICATIONS[classification]} {source_name}. Evidence:{" "}
        {evidence.map((report, position) => (
          <span key={report.url + report.name}>
            {position > 0 && ", "}
            <a href={report.url} rel="noreferrer nofollow" className={LINK}>
              {report.name}
            </a>
          </span>
        ))}
        . Known to SENTINEL since {formatDate(known_since)}.
      </p>
    </>
  );
}

/** What the marks on this map mean. */
export function Legend({ graph }: { graph: Graph }) {
  const bases = new Set(graph.edges.map(({ links }) => basisOf(links)));
  const types = [...new Set([...graph.nodes.values()].map(({ node }) => node.type))];
  return (
    <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted">
      <ul aria-label="Lines" className="flex flex-wrap gap-x-5 gap-y-2">
        {BASES.filter((basis) => bases.has(basis)).map((basis) => (
          <li key={basis} className="flex items-center gap-2">
            <svg aria-hidden="true" width={44} height={8}>
              <path d="M0 4H44" className="stroke-volume" {...LINE_STYLES[basis]} />
            </svg>
            {BASIS_LABELS[basis]}
          </li>
        ))}
      </ul>
      <ul aria-label="Nodes" className="flex flex-wrap gap-x-5 gap-y-2">
        {types.map((type) => {
          const { icon: Icon, ink } = NODE_STYLES[type];
          return (
            <li key={type} className="flex items-center gap-1.5">
              <Icon aria-hidden="true" className={`size-4 ${ink}`} />
              {NODE_TYPES[type].one}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** All that the map shows and does, for keyboards and screen readers. */
export function GraphTables({ graph, exploration }: { graph: Graph; exploration: Exploration }) {
  return [...graph.nodes.values()]
    .filter(({ open }) => open)
    .map(({ id, node, children }) => {
      const edges = graph.edges.filter(({ from }) => from === node);
      const missing = children.filter((child) => "count" in child);
      return (
        <div key={id} className="mt-6 overflow-x-auto">
          <table className="w-full min-w-[44rem] text-left">
            <caption className="pb-2 text-left font-semibold">Links of {labelOf(node)}</caption>
            <thead className="text-sm text-muted">
              <tr className="*:border-b *:border-line *:py-2 *:pr-4 *:font-normal">
                <th scope="col">Linked to</th>
                <th scope="col">Type</th>
                <th scope="col">Basis</th>
                <th scope="col">Evidence</th>
                <th scope="col">Go on</th>
              </tr>
            </thead>
            <tbody>
              {edges.map((edge) => (
                <tr key={edge.id} className="align-top *:border-b *:border-line/60 *:py-2.5 *:pr-4">
                  <th scope="row" className="max-w-xs break-words font-medium">
                    {labelOf(edge.to)}
                  </th>
                  <td>{NODE_TYPES[edge.to.type].one}</td>
                  <td>{BASIS_LABELS[basisOf(edge.links)]}</td>
                  <td className="max-w-md">
                    <details>
                      <summary className="text-link">
                        {edge.links.map((link) => describeLink(edge.from, link)).join("; ")}
                      </summary>
                      <Evidence edge={edge} />
                    </details>
                  </td>
                  <td>
                    <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                      {idOf(edge.to) !== graph.root.id && (
                        <Actions node={edge.to} exploration={exploration} />
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {missing.map(({ id: key, type, count }) => (
            <p key={key} className="mt-2 text-sm text-muted">
              {count.toLocaleString("en-GB")} more {NODE_TYPES[type].many} are not listed.
            </p>
          ))}
        </div>
      );
    });
}
