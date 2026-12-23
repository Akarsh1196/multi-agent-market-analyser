"use client";

import { Button } from "@/components/ui/button";
import { Stage } from "@/components/ui/glassy-dashboard";

/** Shown if a page itself breaks. The details stay out of the page. */
export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <Stage>
      <div role="alert">
        <h1 className="text-title font-semibold">This page stopped working</h1>
        <p className="mt-3 text-muted-foreground">The mistake is ours, not yours.</p>
        <Button className="mt-5 h-11 px-5 text-base" onClick={() => retry()}>
          Try again
        </Button>
      </div>
    </Stage>
  );
}
