/** Five lines that become one: the five agents and the Manager. */
export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="4 4 24 24" className={className} aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
        <path d="M6 7c0 8 10 6 10 14M11 7c0 7 5 7 5 14M16 7v14M21 7c0 7-5 7-5 14M26 7c0 8-10 6-10 14" />
      </g>
      <circle cx="16" cy="23.5" r="3.2" className="fill-primary" />
    </svg>
  );
}
