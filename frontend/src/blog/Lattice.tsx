const COLUMNS = 13;
const ROWS = 8;
// Two short steps that lead to every point, as in the lattices behind ML-KEM.
const STEP = { x: 34, y: 9 };
const RISE = { x: -13, y: 32 };
const ORIGIN = { x: 214, y: 128 };

/** A lattice in two dimensions with its two short vectors. */
export function Lattice({ className }: { className?: string }) {
  const points = Array.from({ length: COLUMNS * ROWS }, (_, index) => {
    const column = (index % COLUMNS) - 6;
    const row = Math.floor(index / COLUMNS) - 4;
    return {
      x: ORIGIN.x + column * STEP.x + row * RISE.x,
      y: ORIGIN.y + column * STEP.y + row * RISE.y,
    };
  });
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 428 256"
      preserveAspectRatio="xMidYMid slice"
      className={className}
    >
      {points.map(({ x, y }) => {
        const distance = Math.hypot(x - ORIGIN.x, y - ORIGIN.y);
        return (
          <circle
            key={`${x} ${y}`}
            cx={x}
            cy={y}
            r={3}
            className="fill-volume"
            opacity={Math.max(0.15, 1 - distance / 230)}
          />
        );
      })}
      <g className="stroke-forecast" strokeWidth={2.5} strokeLinecap="round">
        <path d={`M${ORIGIN.x} ${ORIGIN.y}l${STEP.x} ${STEP.y}`} />
        <path d={`M${ORIGIN.x} ${ORIGIN.y}l${RISE.x} ${RISE.y}`} />
      </g>
      <circle cx={ORIGIN.x} cy={ORIGIN.y} r={5} className="fill-ink" />
    </svg>
  );
}
