import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleCheck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { api, type ModelRegistry } from "../api/client";
import { useSession } from "../api/session";
import { AnalystsOnly } from "../components/AnalystsOnly";
import { Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { formatDate, formatTime } from "../format";

const QUERY = ["models"];

export function ModelsPage() {
  return (
    <>
      <p className="mb-2">
        <Link to="/forecast" className="text-link-underlined">
          KEV forecast
        </Link>
      </p>
      <h1 className="text-3xl font-semibold">Forecasting models</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        These models forecast which new CVEs enter KEV within 30 days of their publication. A person
        decides which one serves, and answers for it with their name and a reason. The weekly
        forecast has a model of its own, which is not listed here. New ones are tried in the{" "}
        <Link to="/lab" className="text-link-underlined">
          research lab
        </Link>
        .
      </p>
      <AnalystsOnly
        title="Only analysts can read the models"
        reason="This page names the people who decided about each model, so it is not public."
      >
        <Models />
      </AnalystsOnly>
    </>
  );
}

function Models() {
  const query = useQuery({ queryKey: QUERY, queryFn: ({ signal }) => api.models(signal) });
  return (
    <QueryState query={query} loadingLabel="Loading the models…">
      {(registry) => (
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <Shipped registry={registry} />
          <History registry={registry} />
        </div>
      )}
    </QueryState>
  );
}

interface Choice {
  version: string;
  replaces: string;
}

function Shipped({ registry }: { registry: ModelRegistry }) {
  const { data: session } = useSession();
  const queries = useQueryClient();
  // `replaces` is what served when the person decided. If that changed meanwhile, the server refuses.
  const [choice, setChoice] = useState<Choice>();
  const promotion = useMutation({
    mutationFn: api.promoteModel,
    onSuccess: (current) => {
      queries.setQueryData(QUERY, current);
      setChoice(undefined);
    },
    onError: async () => {
      await queries.invalidateQueries({ queryKey: QUERY });
      const current = queries.getQueryData<ModelRegistry>(QUERY);
      setChoice((before) => before && current && { ...before, replaces: current.serving });
    },
  });
  const mayPromote = session?.member?.role === "administrator";
  const earlier = new Set(registry.promotions.map(({ replaces }) => replaces));
  return (
    <Panel title="Models that can serve">
      <ul className="grid gap-3">
        {registry.models.map(({ version, trained_until, dataset_sha256 }) => {
          const serves = version === registry.serving;
          return (
            <li
              key={version}
              className={`rounded-lg border p-4 ${serves ? "border-forecast bg-raised" : "border-line bg-raised/50"}`}
            >
              <h3 className="text-lg font-semibold break-all">{version}</h3>
              {serves && (
                <p className="mt-1 flex items-center gap-2">
                  <CircleCheck aria-hidden="true" className="size-4.5 text-forecast" />
                  Makes the next forecast
                </p>
              )}
              <p className="mt-2 text-sm">
                Trained on CVEs published until {formatDate(trained_until)}
              </p>
              <p className="mt-1 text-sm break-all text-muted">
                SHA-256 of the training data: {dataset_sha256}
              </p>
              {mayPromote &&
                !serves &&
                (choice?.version === version ? (
                  <PromotionForm
                    choice={choice}
                    pending={promotion.isPending}
                    onPromote={(reason) =>
                      promotion.mutate({
                        model_version: version,
                        replaces: choice.replaces,
                        reason,
                      })
                    }
                    onClose={() => setChoice(undefined)}
                  />
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      promotion.reset();
                      setChoice({ version, replaces: registry.serving });
                    }}
                    className="mt-3 field py-1.5"
                  >
                    {earlier.has(version) ? "Go back to this model" : "Let this model serve"}
                  </button>
                ))}
            </li>
          );
        })}
      </ul>
      <p role="status" className="not-empty:mt-3">
        {promotion.data && `${promotion.data.serving} makes the next forecast.`}
      </p>
      {promotion.error && (
        <p role="alert" className="mt-3 rounded-md border border-critical/50 p-3">
          Nothing was changed: {promotion.error.message} The page shows the current state.
        </p>
      )}
      <p className="mt-4 text-sm text-muted">
        A new model comes with a reviewed change to the code. Nobody can upload one here
        {mayPromote ? "." : ", and only administrators can choose which one serves."}
      </p>
    </Panel>
  );
}

interface FormProps {
  choice: Choice;
  pending: boolean;
  onPromote: (reason: string) => void;
  onClose: () => void;
}

function PromotionForm({ choice, pending, onPromote, onClose }: FormProps) {
  return (
    <form
      aria-label={`Let ${choice.version} serve`}
      onSubmit={(event) => {
        event.preventDefault();
        onPromote(String(new FormData(event.currentTarget).get("reason")));
      }}
      className="mt-3 grid gap-3 border-t border-line pt-3"
    >
      <p>
        It replaces <span className="font-medium break-all">{choice.replaces}</span> from the next
        forecast on. Earlier forecasts stay as they are.
      </p>
      <label className="grid gap-1">
        <span>Reason</span>
        <textarea name="reason" required maxLength={2000} rows={3} className="field" />
      </label>
      <p className="text-sm text-muted">
        Every analyst can read your name and reason, and neither can be changed later.
      </p>
      <div className="flex gap-3">
        <button
          type="submit"
          disabled={pending}
          className="rounded-md bg-volume px-4 py-1.5 font-semibold text-canvas hover:bg-link"
        >
          Let it serve
        </button>
        <button type="button" onClick={onClose} className="field py-1.5 text-muted">
          Close
        </button>
      </div>
    </form>
  );
}

function History({ registry }: { registry: ModelRegistry }) {
  return (
    <Panel title="Who decided">
      {registry.promotions.length === 0 ? (
        <p className="text-muted">
          Nobody has changed the model yet. The first one has served from the start.
        </p>
      ) : (
        <ol className="grid gap-4">
          {registry.promotions.map(({ model_version, replaces, reason, author, at }) => (
            <li key={at} className="border-l-2 border-line pl-4">
              <p className="font-medium break-all">{model_version}</p>
              <p className="text-sm break-all text-muted">replaced {replaces}</p>
              <p className="mt-1 break-words whitespace-pre-line">{reason}</p>
              <p className="mt-1 text-sm text-muted">
                {author}, {formatTime(at)}
              </p>
            </li>
          ))}
        </ol>
      )}
    </Panel>
  );
}
