export function Tags({ names }: { names: readonly string[] }) {
  return (
    <ul aria-label="Done by" className="flex flex-wrap gap-1.5 font-mono text-xs">
      {names.map((name) => (
        <li key={name} className="rounded-sm bg-muted px-1.5 py-0.5">
          {name}
        </li>
      ))}
    </ul>
  );
}
