import { Eye, Footprints, ShieldCheck, TriangleAlert } from "lucide-react";
import { useState } from "react";
import type { ExerciseEvent, ExerciseRun } from "../api/client";
import { Panel } from "../components/Panel";

interface Props {
  run: ExerciseRun;
  onAnother: () => void;
}

const ICONS = {
  entered: Footprints,
  noticed: Eye,
  stopped: ShieldCheck,
  goal_reached: TriangleAlert,
};

/** One run, event by event, so that a team can talk before it sees what comes next. */
export function Playthrough({ run, onAnother }: Props) {
  const [shown, setShown] = useState(1);
  const { timeline, seed } = run;
  const events = timeline.slice(0, shown);
  const over = shown >= timeline.length;
  return (
    <Panel
      title="Play it through"
      action={<span className="text-sm text-muted">Course of events {seed}</span>}
    >
      <p className="max-w-prose text-muted">
        Talk about the questions before you go on. The address of this page keeps this course of
        events, so that everyone can open the same one.
      </p>
      <Track events={events} run={run} />
      <ol aria-live="polite" className="mt-6">
        {events.map((event) => (
          <Entry key={`${event.kind} ${event.stage}`} event={event} run={run} />
        ))}
      </ol>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        {over ? (
          <button type="button" onClick={onAnother} className="field bg-raised font-medium">
            Another course of events
          </button>
        ) : (
          <>
            <button
              type="button"
              onClick={() => setShown(shown + 1)}
              className="field bg-raised font-medium"
            >
              What happens next?
            </button>
            <button
              type="button"
              onClick={() => setShown(timeline.length)}
              className="px-2 py-2 text-link underline-offset-4 hover:underline"
            >
              Show everything
            </button>
          </>
        )}
      </div>
    </Panel>
  );
}

function Entry({ event, run }: { event: ExerciseEvent; run: ExerciseRun }) {
  const { exercise } = run;
  const stage = exercise.stages.find(({ id }) => id === event.stage);
  const Icon = ICONS[event.kind];
  const title = {
    entered: `The intruder reaches a new stage: ${stage?.name}`,
    noticed: "The team notices the intrusion",
    stopped: "The team ends the intrusion in time",
    goal_reached: `Too late: ${exercise.goal}`,
  }[event.kind];
  const colour =
    event.kind === "goal_reached"
      ? "border-warning text-warning"
      : event.kind === "entered"
        ? "border-line text-muted"
        : "border-scenario text-ink";
  return (
    <li
      data-testid="event"
      className="relative grid grid-cols-[2.25rem_minmax(0,1fr)] gap-x-4 pb-6 not-last:before:absolute not-last:before:top-9 not-last:before:bottom-0 not-last:before:left-[1.0625rem] not-last:before:w-px not-last:before:bg-line"
    >
      <span
        className={`flex size-9 items-center justify-center rounded-full border bg-raised ${colour}`}
      >
        <Icon aria-hidden="true" className="size-4.5" />
      </span>
      <div>
        <p className="text-sm text-muted">Day {event.day}</p>
        <h3 className="font-semibold">{title}</h3>
        {event.kind === "entered" && stage && (
          <div className="mt-2 grid max-w-prose gap-3">
            <p>
              <span className="text-muted">What you could see:</span> {stage.signs}
            </p>
            <div className="rounded-lg bg-raised/60 px-4 py-3">
              <p className="text-sm text-muted">Questions for the team</p>
              <ul className="mt-1 grid list-disc gap-1 pl-4">
                {stage.questions.map((question) => (
                  <li key={question}>{question}</li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </div>
    </li>
  );
}

/** The days so far. It grows with each event and does not show how much is still to come. */
function Track({ events, run }: { events: ExerciseEvent[]; run: ExerciseRun }) {
  const last = events.at(-1);
  const days = last?.day ?? 0;
  if (!last || days === 0) {
    return null;
  }
  const at = (day: number) => `${(day / days) * 100}%`;
  const entered = events.filter(({ kind }) => kind === "entered");
  const noticed = events.find(({ kind }) => kind === "noticed");
  return (
    <figure className="mt-6" aria-hidden="true">
      <div className="relative h-9">
        {entered.map((event, index) => {
          const until = entered[index + 1]?.day ?? days;
          const number = run.exercise.stages.findIndex(({ id }) => id === event.stage) + 1;
          return (
            <span
              key={event.stage}
              className="absolute inset-y-0 flex items-center overflow-hidden border-l-2 border-canvas bg-severity-none/70 pl-2 text-sm whitespace-nowrap transition-all duration-500 first:rounded-l-md last-of-type:rounded-r-md motion-reduce:transition-none"
              style={{ left: at(event.day), width: at(until - event.day) }}
            >
              {number}
            </span>
          );
        })}
        {noticed && (
          <span
            className="absolute inset-y-0 rounded-r-md border-l-3 border-scenario bg-scenario/35 transition-all duration-500 motion-reduce:transition-none"
            style={{ left: at(noticed.day), right: 0 }}
          />
        )}
      </div>
      <figcaption className="mt-1 flex justify-between gap-4 text-sm text-muted">
        <span>Day 0</span>
        <span>{noticed ? "Stages by number, green once noticed" : "Stages by number"}</span>
        <span>Day {days}</span>
      </figcaption>
    </figure>
  );
}
