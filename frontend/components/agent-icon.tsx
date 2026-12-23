import { ChartSplineIcon, LandmarkIcon, type LucideIcon, MessageCircleHeartIcon, NewspaperIcon, ShieldAlertIcon } from "lucide-react";
import { Logo } from "@/components/logo";
import type { AgentId, AnalystId } from "@/lib/agents";
import { cn } from "@/lib/utils";

const ICONS: Record<AnalystId, LucideIcon> = {
  news: NewspaperIcon,
  fundamentals: LandmarkIcon,
  technical: ChartSplineIcon,
  sentiment: MessageCircleHeartIcon,
  risk: ShieldAlertIcon,
};

/** The same picture for an agent everywhere. The name always stands next to it. */
export function AgentIcon({ id, className }: { id: AgentId; className?: string }) {
  const Icon = id === "manager" ? Logo : ICONS[id];
  return (
    <span aria-hidden="true" className={cn("grid size-9 shrink-0 place-items-center rounded-lg border border-(--line) bg-(--raised) shadow-sm", className)}>
      <Icon className={id === "manager" ? "size-5" : "size-4.25"} />
    </span>
  );
}
