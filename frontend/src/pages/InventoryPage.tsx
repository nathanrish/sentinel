import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { api, type CryptoInventory, type PlanningAssumptions } from "../api/client";
import { QueryState } from "../components/QueryState";
import { formatDate, formatQuantity, formatShare } from "../format";
import { AssumptionsForm } from "../quantum/AssumptionsForm";
import { MEANINGS } from "../quantum/Exposures";
import { InventoryReaders } from "../quantum/InventoryReaders";
import { Plan } from "../quantum/Plan";
import { ScenarioNote } from "../scenarios/ScenarioNote";

export function InventoryPage() {
  const { inventoryId = "" } = useParams();
  return (
    <>
      <p className="mb-2">
        <Link to="/quantum/inventories" className="text-link-underlined">
          All inventories
        </Link>
      </p>
      <h1 className="text-3xl font-semibold">Migration plan</h1>
      <div className="mt-6">
        <InventoryReaders>
          <Inventory key={inventoryId} id={inventoryId} />
        </InventoryReaders>
      </div>
    </>
  );
}

function Inventory({ id }: { id: string }) {
  const query = useQuery({
    queryKey: ["inventory", id],
    queryFn: ({ signal }) => api.inventory(id, signal),
  });
  return (
    <QueryState query={query} loadingLabel="Loading the inventory…">
      {(found) => (
        <div className="grid gap-6">
          <Facts found={found} />
          <Planning id={id} inventory={found.inventory} />
        </div>
      )}
    </QueryState>
  );
}

const EXPOSURES = Object.keys(MEANINGS) as (keyof typeof MEANINGS)[];

function Facts({ found }: { found: CryptoInventory }) {
  const { inventory, authorisation } = found;
  return (
    <section aria-labelledby="inventory-name" className="panel p-5">
      <h2 id="inventory-name" className="text-xl font-semibold break-words">
        {found.name}
      </h2>
      <p className="mt-1 text-muted">
        Owner: {found.owner}. Imported by {found.author} on {formatDate(found.at)}, allowed by{" "}
        {authorisation.given_by} on {formatDate(authorisation.given_on)}: {authorisation.scope}
      </p>
      <p className="mt-4">
        {formatQuantity(inventory.systems.length, "system")} by the worst that is known about each
        {inventory.completeness !== null &&
          `. The inventory states ${formatShare(inventory.completeness)} of the expected facts`}
        :
      </p>
      <ul className="mt-3 flex flex-wrap gap-3">
        {EXPOSURES.map((exposure) => {
          const count = inventory.systems.filter((system) => system.exposure === exposure).length;
          const { label, icon: Icon, colour } = MEANINGS[exposure];
          return (
            count > 0 && (
              <li
                key={exposure}
                className="flex items-center gap-2 rounded-lg border border-line bg-raised/50 px-4 py-2"
              >
                <Icon aria-hidden="true" className={`size-5 ${colour}`} />
                <span className="figure text-xl">{count}</span> {label}
              </li>
            )
          );
        })}
      </ul>
    </section>
  );
}

function Planning({ id, inventory }: { id: string; inventory: CryptoInventory["inventory"] }) {
  const [outdated, setOutdated] = useState(false);
  const planning = useMutation({
    mutationFn: (assumptions: PlanningAssumptions) => api.planMigration(id, assumptions),
    onMutate: () => setOutdated(false),
  });
  return (
    <>
      <ScenarioNote madeUp={false}>
        It does not predict quantum computers: nobody knows when one can break today's cryptography.
        The plan is as good as the years that you enter, and it is not saved.
      </ScenarioNote>
      <AssumptionsForm
        systems={inventory.systems.filter(({ exposure }) => exposure === "vulnerable")}
        busy={planning.isPending}
        onPlan={(assumptions) => planning.mutate(assumptions)}
        onEdit={() => setOutdated(true)}
      />
      <p role="status" className="empty:hidden">
        {planning.isPending && "Planning…"}
        {planning.data &&
          outdated &&
          "You changed the assumptions after this plan. Plan again to see what that changes."}
      </p>
      {planning.error && (
        <p role="alert" className="rounded-md border border-critical/50 p-3">
          There is no plan: {planning.error.message}
        </p>
      )}
      {planning.data && <Plan plan={planning.data} inventory={inventory} />}
    </>
  );
}
