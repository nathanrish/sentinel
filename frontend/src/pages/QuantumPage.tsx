import { useQuery } from "@tanstack/react-query";
import { type FormEvent, useId } from "react";
import { Link, useSearchParams } from "react-router";
import { api } from "../api/client";
import { Panel } from "../components/Panel";
import { QueryState } from "../components/QueryState";
import { Deadlines } from "../quantum/Deadlines";
import { Exposures } from "../quantum/Exposures";
import { Standards } from "../quantum/Standards";

const EXAMPLES = ["RSA-2048", "X25519MLKEM768", "ML-KEM-768", "AES-256"];
/** The most names that the server takes at once. */
const MOST_NAMES = 50;

export function QuantumPage() {
  const catalogue = useQuery({
    queryKey: ["quantum-standards"],
    queryFn: ({ signal }) => api.quantumStandards(signal),
  });
  return (
    <>
      <h1 className="text-3xl font-semibold">Quantum readiness</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        A large quantum computer would break much of today's public-key cryptography. None can do so
        today, and nobody knows when one will. This page shows what is exposed, what to move to, and
        by when.
      </p>
      <p className="-mt-3 mb-6">
        <Link to="/quantum/inventories" className="text-link-underlined">
          Plan the move of your own systems
        </Link>
      </p>
      <div className="grid gap-6">
        <NameCheck />
        <QueryState query={catalogue} loadingLabel="Loading standards and deadlines…">
          {({ checked_on, standards, deadlines }) => (
            <>
              <Deadlines deadlines={deadlines} checkedOn={checked_on} />
              <Standards standards={standards} />
            </>
          )}
        </QueryState>
      </div>
    </>
  );
}

function NameCheck() {
  const [search, setSearch] = useSearchParams();
  const hint = useId();
  const asked = search.getAll("name").filter((name) => name.trim() !== "");
  const names = asked.length > 0 ? asked.slice(0, MOST_NAMES) : EXAMPLES;
  const query = useQuery({
    queryKey: ["quantum-exposure", names],
    queryFn: ({ signal }) => api.quantumExposure(names, signal),
    placeholderData: (previous) => previous,
  });

  function check(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = String(new FormData(event.currentTarget).get("names"));
    const entered = text.split(/[\n,]/).flatMap((name) => name.trim() || []);
    setSearch(entered.map((name): [string, string] => ["name", name]));
  }

  return (
    <Panel title="What is exposed?">
      <form onSubmit={check} className="mb-5 grid max-w-2xl gap-2">
        <label className="grid gap-1">
          <span>Names of algorithms or cipher suites</span>
          <textarea
            // A new address, such as after "Back", brings its own names.
            key={asked.join("\n")}
            name="names"
            rows={3}
            defaultValue={asked.join("\n")}
            placeholder={"RSA-2048\nTLS_AES_128_GCM_SHA256"}
            aria-describedby={hint}
            className="field"
          />
        </label>
        <p id={hint} className="text-sm text-muted">
          One on each line, or with commas between them.
        </p>
        <button
          type="submit"
          className="justify-self-start rounded-md bg-volume px-4 py-2 font-semibold text-canvas hover:bg-link"
        >
          Check names
        </button>
      </form>
      {asked.length === 0 && <p className="mb-3 text-muted">Four examples:</p>}
      {asked.length > MOST_NAMES && (
        <p className="mb-3">Only the first {MOST_NAMES} names were checked.</p>
      )}
      <QueryState query={query} loadingLabel="Checking the names…">
        {(exposures) => <Exposures exposures={exposures} />}
      </QueryState>
      <p className="mt-4 text-sm text-muted">
        Judged from the names alone, which say nothing about keys, settings or the software that
        uses them. Which algorithms are vulnerable follows{" "}
        <a href="https://csrc.nist.gov/pubs/ir/8547/final" className="text-link-underlined">
          NIST IR 8547
        </a>
        .
      </p>
    </Panel>
  );
}
