import { type ReactNode, useState } from "react";
import type { CryptoSystem, PlanningAssumptions } from "../api/client";
import { Panel } from "../components/Panel";
import { readAssumptions, signsOnly, yearFields } from "./assumptions";

interface Props {
  /** The systems that have to move. */
  systems: CryptoSystem[];
  busy: boolean;
  onPlan: (assumptions: PlanningAssumptions) => void;
  /** Called when a field changes, so that an old plan can be told from a current one. */
  onEdit: () => void;
}

export function AssumptionsForm({ systems, busy, onPlan, onEdit }: Props) {
  const [problem, setProblem] = useState<string>();

  function submit(fields: FormData) {
    try {
      const assumptions = readAssumptions(fields, systems);
      setProblem(undefined);
      onPlan(assumptions);
    } catch (error) {
      setProblem((error as Error).message);
    }
  }

  return (
    <Panel title="Your assumptions">
      <form
        aria-label="Your assumptions"
        onChange={onEdit}
        onSubmit={(event) => {
          event.preventDefault();
          submit(new FormData(event.currentTarget));
        }}
        className="grid gap-6"
      >
        <p className="max-w-prose text-muted">
          Enter each number of years as a range from the least to the most. SENTINEL suggests none.
          What stays empty is planned as unknown.
        </p>
        <div className="grid gap-5 lg:grid-cols-2">
          <Years
            label="Years until a quantum computer could break today's public-key cryptography"
            names={yearFields("horizon")}
          />
          <label className="grid content-start gap-1">
            <span>Where that range comes from</span>
            <input
              name="basis"
              required
              maxLength={1000}
              placeholder="Agreed by the security board"
              className="field"
            />
          </label>
        </div>
        <ul aria-label="Years for each system" className="grid">
          {systems.map((system) => (
            <Row key={system.ref} name={system.name}>
              {signsOnly(system) ? (
                <p className="self-end pb-2 text-sm text-muted">
                  It only signs, so secrecy does not count.
                </p>
              ) : (
                <Years
                  label="Data must stay secret"
                  about={system.name}
                  names={yearFields("secret", system.ref)}
                />
              )}
              <Years
                label="The move takes"
                about={system.name}
                names={yearFields("move", system.ref)}
              />
            </Row>
          ))}
          <Row name="Every other system" note="Used where a system above has no years of its own">
            <Years
              label="Data must stay secret"
              about="every other system"
              names={yearFields("secret")}
            />
            <Years label="The move takes" about="every other system" names={yearFields("move")} />
          </Row>
        </ul>
        {problem && (
          <p role="alert" className="rounded-md border border-critical/50 p-3">
            {problem}
          </p>
        )}
        <button
          type="submit"
          disabled={busy}
          className="justify-self-start rounded-md bg-volume px-4 py-2 font-semibold text-canvas hover:bg-link"
        >
          Plan the move
        </button>
      </form>
    </Panel>
  );
}

function Row({ name, note, children }: { name: string; note?: string; children: ReactNode }) {
  return (
    <li className="grid gap-x-8 gap-y-3 border-t border-line py-4 md:grid-cols-3">
      <div className="min-w-0">
        <h3 className="font-medium break-words">{name}</h3>
        {note && <p className="text-sm text-muted">{note}</p>}
      </div>
      {children}
    </li>
  );
}

interface YearsProps {
  label: string;
  /** The system, for people who cannot see in which row a field stands. */
  about?: string;
  names: { low: string; high: string };
}

function Years({ label, about, names }: YearsProps) {
  return (
    <fieldset>
      <legend className="mb-1">
        {label}
        {about && (
          <>
            {" "}
            <span className="sr-only">for {about}</span>
          </>
        )}
      </legend>
      <div className="flex items-center gap-2">
        <YearInput label="From" name={names.low} />
        <span aria-hidden="true">to</span>
        <YearInput label="To" name={names.high} />
        <span className="text-muted">years</span>
      </div>
    </fieldset>
  );
}

function YearInput({ label, name }: { label: string; name: string }) {
  return (
    <input
      type="number"
      name={name}
      aria-label={label}
      min={0}
      max={100}
      step="any"
      className="field w-20 tabular-nums"
    />
  );
}
