import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { QueryState } from "../components/QueryState";
import { ScenarioReport } from "../scenarios/ScenarioReport";

export function ScenariosPage() {
  const query = useQuery({
    queryKey: ["scenario-example"],
    queryFn: ({ signal }) => api.scenarioExample(signal),
  });
  return (
    <>
      <h1 className="text-3xl font-semibold">Defence scenarios</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        Which defensive measures leave the least loss for the money, and which assumption that
        answer depends on.
      </p>
      <QueryState query={query} loadingLabel="Calculating the example…">
        {({ scenario, result }) => <ScenarioReport scenario={scenario} result={result} madeUp />}
      </QueryState>
    </>
  );
}
