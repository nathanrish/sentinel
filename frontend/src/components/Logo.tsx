/** An omega drawn as an aperture that is open at the bottom. */
export function Logo({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={`fill-none ${className}`}>
      <path
        d="M4 27h7.2v-3.1a10.4 10.4 0 1 1 9.6 0V27H28"
        className="stroke-volume"
        strokeWidth={3}
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      <circle cx={16} cy={14.6} r={3.4} className="fill-exploited" />
    </svg>
  );
}
