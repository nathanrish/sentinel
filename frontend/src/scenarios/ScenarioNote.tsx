import { FlaskConical } from "lucide-react";
import type { ReactNode } from "react";

interface Props {
  /** Set if the numbers describe nobody. */
  madeUp: boolean;
  children: ReactNode;
}

/** Stands above every result that rests on assumptions and not on observations. */
export function ScenarioNote({ madeUp, children }: Props) {
  return (
    <p className="flex items-start gap-3 rounded-lg border border-scenario/60 bg-scenario/10 px-4 py-3">
      <FlaskConical aria-hidden="true" className="mt-0.5 size-5 shrink-0" />
      <span>
        <strong>This is a scenario, not a forecast.</strong> {children}
        {madeUp && " Its numbers are made up and describe no real organisation."}
      </span>
    </p>
  );
}
