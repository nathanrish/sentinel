import { useQuery } from "@tanstack/react-query";
import { NavLink, useParams, useSearchParams } from "react-router";
import { api, type ExerciseRun, type ExerciseSummary } from "../api/client";
import { QueryState } from "../components/QueryState";
import { Playthrough } from "../exercises/Playthrough";
import { RunShares } from "../exercises/RunShares";
import { formatShare } from "../format";
import { Assumptions } from "../scenarios/Assumptions";
import { ScenarioNote } from "../scenarios/ScenarioNote";

/** The highest seed that the server takes. */
const LAST_SEED = 2 ** 31 - 1;

export function ExercisesPage() {
  const { exerciseId } = useParams();
  const query = useQuery({
    queryKey: ["exercises"],
    queryFn: ({ signal }) => api.exercises(signal),
  });
  return (
    <>
      <h1 className="text-3xl font-semibold">Tabletop exercises</h1>
      <p className="mt-2 mb-6 max-w-prose text-muted">
        Talk an intrusion through as a team before one happens: what you would see, who decides, and
        whether you would be in time.
      </p>
      <QueryState query={query} loadingLabel="Loading the exercises…">
        {(exercises) => {
          const id = exerciseId ?? exercises[0]?.id;
          return id === undefined ? (
            <p className="text-muted">There is no exercise yet.</p>
          ) : (
            <div className="grid gap-6">
              <Choice exercises={exercises} chosen={id} />
              <Exercise id={id} />
            </div>
          );
        }}
      </QueryState>
    </>
  );
}

function Choice({ exercises, chosen }: { exercises: ExerciseSummary[]; chosen: string }) {
  return (
    <nav aria-label="Exercises" className="grid gap-3 md:grid-cols-3">
      {exercises.map(({ id, title, situation }) => (
        <NavLink
          key={id}
          to={`/exercises/${id}`}
          aria-current={id === chosen ? "page" : undefined}
          className={`rounded-xl border p-4 ${id === chosen ? "border-scenario bg-raised" : "border-line bg-panel hover:border-severity-none"}`}
        >
          <span className="block text-lg font-semibold">{title}</span>
          <span className="mt-1 block text-sm text-muted">{situation}</span>
        </NavLink>
      ))}
    </nav>
  );
}

function Exercise({ id }: { id: string }) {
  const [search, setSearch] = useSearchParams();
  const asked = Number(search.get("course") ?? 1);
  const seed = Number.isInteger(asked) && asked >= 0 && asked <= LAST_SEED ? asked : 1;
  const query = useQuery({
    queryKey: ["exercise", id, seed],
    queryFn: ({ signal }) => api.exercise(id, seed, signal),
    // Keep the page in place while another course loads, but never show another exercise.
    placeholderData: (previous) => (previous?.exercise.id === id ? previous : undefined),
  });
  return (
    <QueryState query={query} loadingLabel="Playing the exercise 1,000 times…">
      {(run) => (
        <Report
          run={run}
          onAnother={() => setSearch({ course: String(seed < LAST_SEED ? seed + 1 : 0) })}
        />
      )}
    </QueryState>
  );
}

function Report({ run, onAnother }: { run: ExerciseRun; onAnother: () => void }) {
  const { exercise, outcome, shifts, model_assumptions, seed } = run;
  const inTime = (share: number) => `${formatShare(share)} stopped in time`;
  return (
    <>
      <ScenarioNote madeUp>
        It is a simulation for discussion and does not say what will happen.
      </ScenarioNote>
      <p>
        <span className="text-muted">What the team wants to prevent:</span>{" "}
        <strong>{exercise.goal}</strong>
      </p>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Playthrough key={`${exercise.id} ${seed}`} run={run} onAnother={onAnother} />
        <RunShares run={run} />
      </div>
      <Assumptions
        assumptions={exercise.assumptions}
        ofTheModel={model_assumptions}
        likely={outcome.stopped}
        likelyLabel={inTime(outcome.stopped)}
        highest={1}
        ends={shifts.map(({ assumption, end, outcome: { stopped } }) => ({
          assumption,
          end,
          value: stopped,
          label: inTime(stopped),
        }))}
      />
    </>
  );
}
