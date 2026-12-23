import { AgentIcon } from "@/components/agent-icon";
import { Tags } from "@/components/tags";
import { ANALYSTS, MANAGER } from "@/lib/agents";
import { cn } from "@/lib/utils";

/** One line for each agent, from its row to the Manager. On a phone the Manager stands below, so the lines run down. */
const ACROSS = [10, 30, 50, 70, 90].map((y) => `M0 ${y}C60 ${y} 45 50 100 50`);
const DOWN = [10, 30, 50, 70, 90].map((x) => `M${x} 0C${x} 60 50 40 50 100`);

/** The five agents and the Manager. The idea of the light on the lines is from "Animated Beam" on 21st.dev by @dillionverma. */
export function Team({ className }: { className?: string }) {
  return (
    <div className={cn("grid items-center sm:grid-cols-[minmax(0,1fr)_4.5rem_minmax(0,11.5rem)]", className)}>
      <ul className="grid gap-2">
        {ANALYSTS.map((agent) => (
          <li key={agent.id} className="glass-panel flex min-h-16 items-center gap-3 rounded-tile px-3 py-2.5">
            <AgentIcon id={agent.id} />
            <div className="min-w-0 grow">
              <h3 className="text-sm font-semibold">{agent.name}</h3>
              <p className="text-xs text-muted-foreground">{agent.work}</p>
            </div>
            <Tags names={agent.by} className="shrink-0 flex-col items-end" />
          </li>
        ))}
      </ul>
      <div aria-hidden="true" className="relative h-11 sm:h-full">
        <Lines paths={DOWN} className="opacity-45 sm:hidden" />
        <Lines paths={ACROSS} className="opacity-45 max-sm:hidden" />
        <Lines paths={ACROSS} className="animate-travel stroke-3 text-primary max-sm:hidden" />
      </div>
      <div className="dark glass-panel rounded-panel bg-(image:--feature) p-4 text-foreground">
        <AgentIcon id="manager" />
        <h3 className="mt-3 font-semibold">{MANAGER.name}</h3>
        <p className="mt-1 text-xs text-muted-foreground">{MANAGER.work}</p>
        <Tags names={MANAGER.by} className="mt-3" />
      </div>
    </div>
  );
}

function Lines({ paths, className }: { paths: string[]; className: string }) {
  return (
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" className={cn("absolute inset-0 size-full fill-none stroke-[1.5]", className)}>
      {paths.map((line) => (
        <path key={line} d={line} vectorEffect="non-scaling-stroke" className="stroke-current" />
      ))}
    </svg>
  );
}
