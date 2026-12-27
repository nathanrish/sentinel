import type { Purpose, QuantumStandard } from "../api/client";
import { Panel } from "../components/Panel";
import { formatDate } from "../format";

const PURPOSES: Record<Purpose, string> = {
  key_establishment: "Agrees on keys",
  signature: "Signs",
};

export function Standards({ standards }: { standards: QuantumStandard[] }) {
  return (
    <Panel title="Standards to move to">
      <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {standards.map((standard) => {
          const final = standard.status === "final";
          return (
            <li
              key={standard.id}
              className={`rounded-lg border p-4 ${final ? "border-line bg-raised/50" : "border-dashed border-line"}`}
            >
              <h3 className="figure text-xl">{standard.algorithm}</h3>
              <p className="mt-1 text-sm text-muted">{standard.title}</p>
              <p className="mt-3">{PURPOSES[standard.purpose]}</p>
              <p className="mt-1 text-sm">
                {final
                  ? `Final since ${formatDate(standard.published_on)}`
                  : "Still in development"}
              </p>
              <p className="mt-1 text-sm text-muted">
                {standard.authority},{" "}
                <a href={standard.url} className="text-link-underlined">
                  {final ? standard.id : "source"}{" "}
                  <span className="sr-only">for {standard.algorithm}</span>
                </a>
              </p>
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}
