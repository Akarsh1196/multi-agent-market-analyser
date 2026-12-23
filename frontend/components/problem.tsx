import { Button } from "@/components/ui/button";

type ProblemProps = {
  ticker?: string;
  title: string;
  text: string;
  retryLabel?: string;
  onRetry?: () => void;
  heading?: "h1" | "h2";
};

export function Problem({ ticker, title, text, retryLabel = "Try again", onRetry, heading: Heading = "h1" }: ProblemProps) {
  return (
    <div role="alert" className="max-w-2xl rounded-lg border border-l-4 border-l-destructive bg-card p-5">
      {ticker && <p className="mb-1 font-mono">{ticker}</p>}
      <Heading className="text-xl font-semibold">{title}</Heading>
      <p className="mt-1 text-muted-foreground">{text}</p>
      {onRetry && (
        <Button variant="outline" className="mt-4 h-11 px-4 text-base" onClick={onRetry}>
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
