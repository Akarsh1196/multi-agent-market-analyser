"use client";

import { ArrowRightIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { wantReport } from "@/lib/report";
import { parseTicker, stockPath } from "@/lib/ticker";

export function SearchBox({ label = "Stock ticker" }: { label?: string }) {
  const router = useRouter();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);

  function search(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = input.current?.value ?? "";
    const ticker = parseTicker(text);
    if (ticker) {
      setError(null);
      wantReport(ticker);
      router.push(stockPath(ticker));
      return;
    }
    // What was typed is not repeated, only what to do about it.
    setError(text.trim() ? "That can't be a ticker. Try one like TCS.NS or AAPL." : "Type a ticker first, like TCS.NS or AAPL.");
    input.current?.focus();
  }

  return (
    <form onSubmit={search} noValidate role="search">
      <label htmlFor={id} className="mb-2 block font-medium">
        {label}
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <Input
          ref={input}
          id={id}
          name="ticker"
          placeholder="TCS.NS"
          maxLength={24}
          autoComplete="off"
          autoCapitalize="characters"
          autoCorrect="off"
          spellCheck={false}
          enterKeyHint="search"
          aria-invalid={error !== null}
          aria-describedby={`${id}-help`}
          onChange={() => setError(null)}
          className="h-13 bg-card px-4 font-mono text-lg uppercase md:text-lg dark:bg-card"
        />
        <Button type="submit" className="h-13 gap-2 px-6 text-base font-semibold [&_svg]:transition-transform hover:[&_svg]:translate-x-0.5">
          Look up stock
          <ArrowRightIcon />
        </Button>
      </div>
      <p id={`${id}-help`} role="status" className={error ? "mt-2 text-sm text-destructive" : "mt-2 text-sm text-muted-foreground"}>
        {error ?? "Add .NS for NSE and .BO for BSE. US stocks need no ending."}
      </p>
    </form>
  );
}
