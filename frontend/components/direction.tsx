import { ArrowDownRightIcon, ArrowUpRightIcon, CircleHelpIcon, MinusIcon, ShuffleIcon } from "lucide-react";
import { cn } from "@/lib/utils";

const DIRECTIONS: Record<string, { icon: typeof MinusIcon; className: string }> = {
  positive: { icon: ArrowUpRightIcon, className: "text-positive" },
  negative: { icon: ArrowDownRightIcon, className: "text-negative" },
  mixed: { icon: ShuffleIcon, className: "text-mixed" },
  neutral: { icon: MinusIcon, className: "text-muted-foreground" },
};

/** A direction always comes with its word and an icon, never as a colour alone. */
export function Direction({ name, className }: { name: string; className?: string }) {
  const { icon: Icon, className: color } = DIRECTIONS[name] ?? { icon: CircleHelpIcon, className: "text-muted-foreground" };
  return (
    <span className={cn("inline-flex items-center gap-1.5 font-medium", color, className)}>
      <Icon aria-hidden="true" className="size-4 shrink-0" />
      <span className="inline-block first-letter:uppercase">{name}</span>
    </span>
  );
}
