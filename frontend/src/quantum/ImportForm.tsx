import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { useNavigate } from "react-router";
import { api } from "../api/client";
import { Panel } from "../components/Panel";

/** Import a CycloneDX bill of materials, with who allowed it. */
export function ImportForm() {
  const queries = useQueryClient();
  const navigate = useNavigate();
  const save = useMutation({
    mutationFn: async (form: HTMLFormElement) => {
      const fields = new FormData(form);
      const chosen = (form.elements.namedItem("bill") as HTMLInputElement).files?.[0];
      const text = (name: string) => String(fields.get(name));
      return api.importInventory({
        name: text("name"),
        owner: text("owner"),
        authorisation: {
          given_by: text("given_by"),
          scope: text("scope"),
          given_on: text("given_on"),
          valid_until: text("valid_until") || null,
        },
        bill: await readBill(chosen),
      });
    },
    onSuccess: async ({ id }) => {
      await queries.invalidateQueries({ queryKey: ["inventories"] });
      navigate(`/quantum/inventories/${id}`);
    },
  });

  return (
    <Panel title="Import an inventory">
      <form
        aria-label="Import an inventory"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate(event.currentTarget);
        }}
        className="grid max-w-3xl gap-5"
      >
        <Field label="Bill of materials" hint="CycloneDX 1.6 or 1.7 as JSON, from a scanner">
          <input
            type="file"
            name="bill"
            accept=".json,application/json"
            required
            className="max-w-full text-muted file:mr-3 file:cursor-pointer file:rounded-md file:border file:border-line file:bg-raised file:px-3 file:py-2 file:text-ink"
          />
        </Field>
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Name">
            <input name="name" required maxLength={200} placeholder="Web shop" className="field" />
          </Field>
          <Field label="Owner of the systems">
            <input name="owner" required maxLength={200} className="field" />
          </Field>
        </div>
        <fieldset className="grid gap-5 rounded-lg border border-line p-4 sm:grid-cols-2">
          <legend className="px-1 font-medium">Authorisation</legend>
          <Field label="Given by">
            <input name="given_by" required maxLength={200} className="field" />
          </Field>
          <Field label="What it allows">
            <input name="scope" required maxLength={1000} className="field" />
          </Field>
          <Field label="Given on">
            <input type="date" name="given_on" required className="field" />
          </Field>
          <Field label="Valid until" hint="Empty if it has no end">
            <input type="date" name="valid_until" className="field" />
          </Field>
        </fieldset>
        <p className="text-sm text-muted">
          Every analyst on this server can read the inventory. It cannot be changed or deleted here
          afterwards. SENTINEL records the authorisation and cannot check it.
        </p>
        {save.error && (
          <p role="alert" className="rounded-md border border-critical/50 p-3">
            Nothing was imported: {save.error.message}
          </p>
        )}
        <button
          type="submit"
          disabled={save.isPending}
          className="justify-self-start rounded-md bg-volume px-4 py-2 font-semibold text-canvas hover:bg-link"
        >
          {save.isPending ? "Importing…" : "Import"}
        </button>
      </form>
    </Panel>
  );
}

async function readBill(file: File | undefined): Promise<Record<string, unknown>> {
  if (!file) {
    throw new Error("Choose a file first.");
  }
  let bill: unknown;
  try {
    bill = JSON.parse(await file.text());
  } catch {
    throw new Error("The file is not JSON.");
  }
  if (typeof bill !== "object" || bill === null || Array.isArray(bill)) {
    throw new Error("The file holds no bill of materials.");
  }
  return bill as Record<string, unknown>;
}

function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    // biome-ignore lint/a11y/noLabelWithoutControl: the control is the child
    <label className="grid content-start gap-1">
      <span>{label}</span>
      {children}
      {hint && <span className="text-sm text-muted">{hint}</span>}
    </label>
  );
}
