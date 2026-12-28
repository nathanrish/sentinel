import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { api, type InventorySummary } from "../api/client";
import { Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { formatDate, formatQuantity, formatShare } from "../format";
import { ImportForm } from "../quantum/ImportForm";
import { InventoryReaders } from "../quantum/InventoryReaders";

export function InventoriesPage() {
  return (
    <>
      <p className="mb-2">
        <Link to="/quantum" className="text-link-underlined">
          Quantum readiness
        </Link>
      </p>
      <h1 className="text-3xl font-semibold">Migration plan</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        Import a list of the cryptography that your systems use, and see in which order to move them
        to post-quantum algorithms.
      </p>
      <InventoryReaders>
        <div className="grid gap-6">
          <Inventories />
          <ImportForm />
        </div>
      </InventoryReaders>
    </>
  );
}

function Inventories() {
  const query = useQuery({
    queryKey: ["inventories"],
    queryFn: ({ signal }) => api.inventories(signal),
  });
  return (
    <Panel title="Inventories">
      <QueryState query={query} loadingLabel="Loading the inventories…">
        {(inventories) =>
          inventories.length === 0 ? (
            <p className="text-muted">None yet. Import the first one below.</p>
          ) : (
            <ul className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {inventories.map((inventory) => (
                <Summary key={inventory.id} {...inventory} />
              ))}
            </ul>
          )
        }
      </QueryState>
    </Panel>
  );
}

function Summary({ id, name, owner, author, at, systems, assets, completeness }: InventorySummary) {
  return (
    <li>
      <Link
        to={`/quantum/inventories/${id}`}
        className="block h-full rounded-lg border border-line bg-raised/50 p-4 hover:border-severity-none"
      >
        <span className="block text-lg font-semibold break-words">{name}</span>
        <span className="block text-sm text-muted">Owner: {owner}</span>
        <span className="mt-3 block">
          {formatQuantity(systems, "system")}, {formatQuantity(assets, "cryptographic asset")}
        </span>
        <span className="block text-sm">
          {completeness === null
            ? "No facts about its cryptography"
            : `${formatShare(completeness)} of the expected facts are stated`}
        </span>
        <span className="mt-3 block text-sm text-muted">
          Imported by {author} on {formatDate(at)}
        </span>
      </Link>
    </li>
  );
}
