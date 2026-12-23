/** A line that goes up and down by chance, like a share price. The same seed always draws the same line. */
function walk(seed: number, height: number, roughness: number) {
  let state = seed;
  let offset = 0;
  const points = Array.from({ length: 81 }, (_, step) => {
    state = (state * 16807) % 2147483647;
    offset = offset * 0.94 + (state / 2147483647 - 0.5) * roughness;
    return `${step * 20} ${Math.round(height + offset)}`;
  });
  return `M0 900L${points.join("L")}L1600 900Z`;
}

// The farthest first.
const RIDGES = [walk(11, 430, 46), walk(29, 520, 58), walk(5, 610, 70), walk(83, 700, 78), walk(47, 790, 84)];

/** The background: five ridges like the five agents, and one sun like the Manager. Drawn by code, so no photo is loaded. */
export function Scene() {
  return (
    <div aria-hidden="true" className="fixed inset-0 -z-10 overflow-hidden bg-linear-to-b from-(--sky-high) to-(--sky-low) to-65%">
      {/* Half behind the right edge of the window, so the glass has something to show. */}
      <div className="absolute top-[14%] left-[calc(50%+min(50%-3.5rem,43rem))] size-[min(19rem,42vw)] -translate-x-1/2 rounded-full bg-(--sun) shadow-[0_0_9rem_4rem_color-mix(in_oklab,var(--sun-glow)_55%,transparent)]" />
      <svg viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice" className="absolute inset-0 size-full">
        {RIDGES.map((path, index) => (
          <g key={index}>
            <linearGradient id={`ridge-${index}`} x1="0" y1={380 + index * 90} x2="0" y2="900" gradientUnits="userSpaceOnUse">
              <stop offset="0" stopColor={`var(--ridge-${index + 1})`} />
              <stop offset="0.75" stopColor="var(--mist)" />
            </linearGradient>
            <path d={path} fill={`url(#ridge-${index})`} />
          </g>
        ))}
      </svg>
    </div>
  );
}
