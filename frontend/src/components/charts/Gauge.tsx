interface Props {
  /** From 0 to 1. */
  share: number;
  stroke: string;
  value: string;
  caption: string;
}

const RADIUS = 52;
const SWEEP = 0.72;
const LENGTH = 2 * Math.PI * RADIUS;

/** One value on an open ring. */
export function Gauge({ share, stroke, value, caption }: Props) {
  const arc = LENGTH * SWEEP;
  return (
    <div className="relative mx-auto size-40">
      <svg viewBox="0 0 128 128" aria-hidden="true" className="size-full fill-none">
        <g transform={`rotate(${90 + ((1 - SWEEP) * 360) / 2} 64 64)`} strokeWidth={9}>
          <circle
            cx={64}
            cy={64}
            r={RADIUS}
            strokeDasharray={`${arc} ${LENGTH}`}
            className="stroke-raised"
          />
          {share > 0 && (
            <circle
              cx={64}
              cy={64}
              r={RADIUS}
              strokeDasharray={`${Math.max(arc * share, 2)} ${LENGTH}`}
              className={stroke}
            />
          )}
        </g>
      </svg>
      <p className="absolute inset-0 flex flex-col items-center justify-center">
        <span className={`figure ${value.length > 6 ? "text-lg" : "text-3xl"}`}>{value}</span>
        <span className="text-sm text-muted">{caption}</span>
      </p>
    </div>
  );
}
