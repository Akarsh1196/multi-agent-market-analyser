import { Button } from "@/components/ui/button";

type ProblemProps = {
  ticker?: string;
  title: string;
  text: string;
  retryLabel?: string;
  onRetry?: () => void;
  heading?: "h1" | "h2";
  children?: React.ReactNode;
};

export function Problem({ ticker, title, text, retryLabel = "Try again", onRetry, heading: Heading = "h1", children }: ProblemProps) {
  function retry() {
    // This button disappears. Without this the keyboard would start again at the top of the page.
    document.getElementById("content")?.focus({ preventScroll: true });
    onRetry?.();
  }

  return (
    <div role="alert" className="max-w-2xl rounded-lg border border-l-4 border-l-destructive bg-card p-5">
      {ticker && <p className="mb-1 font-mono">{ticker}</p>}
      <Heading className="text-xl font-semibold">{title}</Heading>
      <p className="mt-1 text-muted-foreground">{text}</p>
      {children}
      {onRetry && (
        <Button variant="outline" className="mt-4 h-11 px-4 text-base" onClick={retry}>
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
