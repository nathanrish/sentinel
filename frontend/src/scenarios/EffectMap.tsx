import type { DefencePlan, Scenario } from "../api/client";
import { useWidth } from "../components/charts/useSize";
import { ChartPanel } from "../components/Panel";
import { formatShare } from "../format";
import { formatAmount, measureName, threatName } from "./model";

const GAP = 14;
const LEFT = 0.38;
const RIGHT = 0.36;

interface Props {
  scenario: Scenario;
  plan: DefencePlan | null;
}

/** Which measure is assumed to reduce the loss of which threat, and by how much. */
export function EffectMap({ scenario, plan }: Props) {
  const { measures, threats, effects, loss_unit, cost_unit } = scenario;
  const [ref, width] = useWidth<HTMLDivElement>();
  const narrow = width < 480;
  const card = narrow ? 140 : 92;
  const rows = Math.max(measures.length, threats.length);
  const height = Math.max(rows * (card + GAP) - GAP, narrow ? 0 : 380);
  const top = (index: number, count: number) => ((index + 0.5) * height) / count - card / 2;
  const chosen = (id: string) => plan?.measures.includes(id) ?? false;

  const units =
    cost_unit === loss_unit
      ? `Costs and losses are in ${loss_unit}.`
      : `Costs are in ${cost_unit}, and losses in ${loss_unit}.`;

  // Each effect has its own place on both cards, in the order of the cards on the other side.
  const arrows = measures.flatMap((measure, row) => {
    const own = threats.flatMap((threat, column) => {
      const effect = effects.find(
        (item) => item.measure === measure.id && item.threat === threat.id,
      );
      return effect ? [{ effect, column }] : [];
    });
    return own.map((item, port) => ({ ...item, row, port, ports: own.length }));
  });
  const arriving = threats.map((_, column) => arrows.filter((arrow) => arrow.column === column));
  const most = Math.max(
    ...arrows.map(({ ports }) => ports),
    ...arriving.map((list) => list.length),
  );
  const thickest = Math.min((card - 12) / most, 26);
  const place = (port: number, ports: number) => card / 2 + (port - (ports - 1) / 2) * thickest;

  return (
    <ChartPanel
      title="What each measure is assumed to do"
      basis={`${units} A wider band stands for a larger likely reduction. The table has the full ranges.`}
      table={{
        headings: ["Measure", "Threat", "Low", "Likely", "High"],
        rows: effects.map(({ measure, threat, reduction }) => [
          measureName(scenario, measure),
          threatName(scenario, threat),
          formatShare(reduction.low),
          formatShare(reduction.likely),
          formatShare(reduction.high),
        ]),
      }}
    >
      <div ref={ref} className="relative" style={{ height }}>
        <svg aria-hidden="true" width={width} height={height} className="absolute inset-0">
          {[...arrows]
            .sort((a, b) => Number(chosen(a.effect.measure)) - Number(chosen(b.effect.measure)))
            .map((arrow) => {
              const { effect, row, column, port, ports } = arrow;
              const arrivals = arriving[column] ?? [];
              const from = top(row, measures.length) + place(port, ports);
              const to =
                top(column, threats.length) + place(arrivals.indexOf(arrow), arrivals.length);
              const start = width * LEFT;
              const end = width * (1 - RIGHT);
              const bend = (end - start) / 2;
              const taken = chosen(effect.measure);
              return (
                <g key={`${effect.measure} ${effect.threat}`}>
                  <path
                    data-testid="effect"
                    d={`M${start} ${from}C${start + bend} ${from} ${end - bend} ${to} ${end} ${to}`}
                    fill="none"
                    strokeWidth={Math.max(effect.reduction.likely * thickest, 1.5)}
                    className={taken ? "stroke-scenario/65" : "stroke-severity-none/60"}
                  />
                  {thickest >= 16 && (
                    <text x={start + 8} y={from + 4} className="fill-ink text-xs font-medium">
                      −{formatShare(effect.reduction.likely)}
                    </text>
                  )}
                </g>
              );
            })}
        </svg>
        <ul aria-label="Measures">
          {measures.map(({ id, name, cost }, index) => (
            <li
              key={id}
              style={{ top: top(index, measures.length), height: card, width: `${LEFT * 100}%` }}
              className={`absolute flex flex-col justify-center rounded-lg border px-2 sm:px-3 ${chosen(id) ? "border-scenario bg-raised" : "border-line bg-panel text-muted"}`}
            >
              <span className="line-clamp-4 leading-snug font-medium">{name}</span>
              <span className="text-sm text-muted">
                Cost {formatAmount(cost)}
                {chosen(id) && <span className="text-ink">, in the plan</span>}
              </span>
            </li>
          ))}
        </ul>
        <ul aria-label="Threats">
          {threats.map(({ id, name, loss }, index) => (
            <li
              key={id}
              style={{ top: top(index, threats.length), height: card, width: `${RIGHT * 100}%` }}
              className="absolute right-0 flex flex-col justify-center rounded-lg border border-line bg-raised px-2 sm:px-3"
            >
              <span className="line-clamp-4 leading-snug font-medium">{name}</span>
              <span className="text-sm text-muted">
                Loss {formatAmount(loss.likely)}
                {plan && `, then ${formatAmount(plan.loss_by_threat[id] ?? loss.likely)}`}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </ChartPanel>
  );
}
