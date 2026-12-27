import { TriangleAlert } from "lucide-react";
import type {
  CryptoInventory,
  MigrationStep,
  QuantumMigrationPlan,
  YearMargin,
} from "../api/client";
import { ChartPanel, Panel } from "../components/Panel";
import { formatQuantity } from "../format";
import { describeMargin, VERDICTS } from "./margin";

interface Props {
  plan: QuantumMigrationPlan;
  inventory: CryptoInventory["inventory"];
}

export function Plan({ plan, inventory }: Props) {
  const names = new Map(
    [...inventory.systems, ...inventory.assets].map(({ ref, name }) => [ref, name]),
  );
  const nameOf = (ref: string) => names.get(ref) ?? ref;
  return (
    <>
      {plan.cycle.length > 0 ? (
        <Cycle names={plan.cycle.map(nameOf)} />
      ) : (
        <Steps plan={plan} nameOf={nameOf} />
      )}
      <div className="grid gap-6 lg:grid-cols-3">
        <Besides
          title="Weak today"
          about="These use something that is too weak already. Replace it now, whatever the plan says."
          none="No system uses anything that is known to be weak today."
          names={plan.weak_today.map(nameOf)}
        />
        <Besides
          title="Still to clarify"
          about="The inventory leaves open what these use, in full or in part."
          none="The inventory says what every system uses."
          names={plan.to_clarify.map(nameOf)}
        />
        <Besides
          title="Not covered by a step"
          about="These algorithms, keys or certificates are vulnerable, weak or unknown, and the inventory ties them to no system."
          none="Everything of concern belongs to a system."
          names={plan.unplaced.map(nameOf)}
        />
      </div>
      <Panel title="What the plan takes for granted">
        <ul className="grid max-w-prose list-disc gap-1 pl-5 text-muted">
          {plan.model_assumptions.map((statement) => (
            <li key={statement}>{statement}</li>
          ))}
        </ul>
      </Panel>
    </>
  );
}

function Steps({ plan, nameOf }: { plan: QuantumMigrationPlan; nameOf: (ref: string) => string }) {
  const { steps, assumptions } = plan;
  const waves = [...new Set(steps.map(({ wave }) => wave))];
  const margins = steps.flatMap(({ margin }) => margin ?? []);
  const scale = {
    low: Math.min(0, ...margins.map(({ low }) => low)),
    high: Math.max(0, ...margins.map(({ high }) => high)),
  };
  return (
    <ChartPanel
      title="Order of the move"
      basis={`Years left to begin, if a quantum computer comes in ${assumptions.horizon.low} to ${assumptions.horizon.high} years. Basis of that range: ${assumptions.horizon_basis}`}
      empty={
        steps.length === 0 &&
        "The inventory shows no system that is known to be quantum-vulnerable. See below for what is unknown."
      }
      table={{
        headings: ["Stage", "System", "Result", "Years left to begin", "Needs first"],
        rows: steps.map((step) => [
          step.wave,
          nameOf(step.system),
          VERDICTS[step.verdict].label,
          describeMargin(step.margin),
          step.after.map(nameOf).join(", ") || "Nothing",
        ]),
      }}
    >
      <ol className="grid gap-6">
        {waves.map((wave) => {
          const inWave = steps.filter((step) => step.wave === wave);
          return (
            <li key={wave}>
              <h3 className="font-semibold">
                Stage {wave}
                <span className="ml-3 text-sm font-normal text-muted">
                  {inWave.length === 1
                    ? "1 system"
                    : `${formatQuantity(inWave.length, "system")}, which can move at the same time`}
                </span>
              </h3>
              <ul className="mt-2 border-l-2 border-line pl-4">
                {inWave.map((step) => (
                  <Step key={step.system} step={step} scale={scale} nameOf={nameOf} />
                ))}
              </ul>
            </li>
          );
        })}
      </ol>
    </ChartPanel>
  );
}

interface StepProps {
  step: MigrationStep;
  scale: YearMargin;
  nameOf: (ref: string) => string;
}

function Step({ step, scale, nameOf }: StepProps) {
  const { label, icon: Icon, colour } = VERDICTS[step.verdict];
  return (
    <li className="grid gap-x-8 gap-y-3 border-t border-line py-4 first:border-t-0 lg:grid-cols-2">
      <div className="min-w-0">
        <h4 className="text-lg font-medium break-words">{nameOf(step.system)}</h4>
        <p className={`mt-1 flex items-center gap-2 ${colour}`}>
          <Icon aria-hidden="true" className="size-4.5 shrink-0" />
          {label}
        </p>
        {step.after.length > 0 && (
          <p className="mt-1 text-sm break-words text-muted">
            After {step.after.map(nameOf).join(", ")}
          </p>
        )}
      </div>
      <div className="self-center">
        <p>{describeMargin(step.margin)}</p>
        {step.margin && <MarginBar margin={step.margin} scale={scale} verdict={step.verdict} />}
      </div>
    </li>
  );
}

interface BarProps {
  margin: YearMargin;
  scale: YearMargin;
  verdict: MigrationStep["verdict"];
}

/** The range on one scale for all systems. Left of the line means that it is too late. */
function MarginBar({ margin, scale, verdict }: BarProps) {
  const span = scale.high - scale.low || 1;
  const at = (value: number) => ((value - scale.low) / span) * 100;
  return (
    <div aria-hidden="true" className="mt-2">
      <div className="relative h-5 overflow-hidden rounded bg-raised/60">
        <span
          className={`absolute top-1 h-3 min-w-1 rounded ${VERDICTS[verdict].bar}`}
          style={{ left: `${at(margin.low)}%`, width: `${at(margin.high) - at(margin.low)}%` }}
        />
        <span
          className="absolute inset-y-0 w-0.5 bg-ink"
          style={{ left: `clamp(0px, ${at(0)}%, calc(100% - 2px))` }}
        />
      </div>
      <div className="relative h-5 text-sm text-muted">
        <span
          className="absolute -translate-x-1/2"
          style={{ left: `clamp(1.1rem, ${at(0)}%, calc(100% - 1.1rem))` }}
        >
          Now
        </span>
      </div>
    </div>
  );
}

function Cycle({ names }: { names: string[] }) {
  return (
    <Panel title="These systems have to move together">
      <p className="flex max-w-prose items-start gap-2">
        <TriangleAlert aria-hidden="true" className="mt-1 size-4.5 shrink-0 text-warning" />
        Each of them needs the next one, and the last is the first again. There is no order until
        one of these links is removed or they move in one step.
      </p>
      <ol aria-label="Circle of systems" className="mt-4 grid gap-2">
        {names.map((name, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: the first system is there twice
          <li key={index} className="rounded-md border border-line bg-raised/50 px-3 py-2">
            {name}
            {index < names.length - 1 && <span className="text-sm text-muted"> needs</span>}
          </li>
        ))}
      </ol>
    </Panel>
  );
}

interface BesidesProps {
  title: string;
  about: string;
  none: string;
  names: string[];
}

function Besides({ title, about, none, names }: BesidesProps) {
  return (
    <Panel title={title}>
      {names.length === 0 ? (
        <p className="text-muted">{none}</p>
      ) : (
        <>
          <p className="text-sm text-muted">{about}</p>
          <ul className="mt-3 grid max-h-64 list-disc gap-1 overflow-auto pl-5">
            {names.map((name, index) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: two parts can have the same name
              <li key={index} className="break-words">
                {name}
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}
