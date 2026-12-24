import type { ReactNode } from "react";

interface Props {
  /** The point it belongs to, in pixels from the corner of the nearest positioned element. */
  x: number;
  y: number;
  /** The width of that element. */
  within: number;
  children: ReactNode;
}

/** A label beside a point, on the side that has room for it. */
export function Tooltip({ x, y, within, children }: Props) {
  const flipped = x > within / 2;
  return (
    <div
      className="pointer-events-none absolute z-20 w-max max-w-64 rounded-md border border-line bg-raised px-3 py-2 text-sm shadow-lg shadow-canvas"
      style={{
        left: x,
        top: y,
        transform: `translate(${flipped ? "calc(-100% - 12px)" : "12px"}, -50%)`,
      }}
    >
      {children}
    </div>
  );
}
