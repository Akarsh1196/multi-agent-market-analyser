import { cn } from "@/lib/utils";

/** Says honestly what is maths, a model, a rule, or written by the LLM. */
export function Tags({ names, className }: { names: readonly string[]; className?: string }) {
  return (
    <ul aria-label="Done by" className={cn("flex flex-wrap gap-1 font-mono text-[0.6875rem] leading-4 font-normal", className)}>
      {names.map((name) => (
        <li key={name} className="rounded-sm bg-(--track) px-1.5">
          {name}
        </li>
      ))}
    </ul>
  );
}
