"use client";

import { ArrowRightIcon, LoaderCircleIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getStock, type Matches, searchStocks } from "@/lib/api";
import { asSentence, exchangeName } from "@/lib/format";
import { wantReport } from "@/lib/report";
import { bestMatch, cleanQuery, fullTicker, MAX_LETTERS, MIN_LETTERS } from "@/lib/search";
import { parseTicker, stockPath } from "@/lib/ticker";
import { cn } from "@/lib/utils";

const PAUSE_MS = 250; // it searches when the typing pauses, not for every letter
const HELP = "Type a name like Asian Paints, or a ticker like AAPL. Enter opens the best match.";

type Found = Matches & { query: string };
type SearchBoxProps = { label?: string; opensUp?: boolean };

/** Text box with suggestions, built like the "combobox" pattern of the WAI-ARIA guide. */
export function SearchBox({ label = "Company name or ticker", opensUp = false }: SearchBoxProps) {
  const router = useRouter();
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const submitted = useRef<AbortController | null>(null);
  const answered = useRef<string | null>(null); // the query that the shown suggestions belong to
  const [text, setText] = useState("");
  const [found, setFound] = useState<Found | null>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [active, setActive] = useState(-1); // the suggestion chosen with the arrow keys
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const query = cleanQuery(text);
  const matches = query.length >= MIN_LETTERS ? (found?.matches ?? []) : [];
  const isShown = isOpen && matches.length > 0;

  useEffect(() => {
    if (query.length < MIN_LETTERS) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      if (answered.current === query) return;
      searchStocks(query, controller.signal).then(
        (answer) => {
          // The Enter key may have asked for the same and been faster. Its choice must stay.
          if (answered.current === query) return;
          answered.current = answer.ok ? query : null;
          // Suggestions are only a help. If they fail, Enter still works and says what is wrong.
          setFound(answer.ok ? { ...answer.data, query } : null);
          setActive(-1);
        },
        () => {}, // more was typed
      );
    }, PAUSE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  function type(value: string) {
    submitted.current?.abort();
    setIsSearching(false);
    setText(value);
    setIsOpen(true);
    setActive(-1);
    setError(null);
  }

  function open(ticker: string) {
    setIsOpen(false);
    setError(null);
    wantReport(ticker);
    router.push(stockPath(ticker));
  }

  function complain(message: string) {
    setError(message);
    setIsOpen(false);
    input.current?.focus();
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isShown && active >= 0) return open(matches[active].ticker);
    const ticker = fullTicker(text);
    if (ticker) return open(ticker);
    if (query.length < MIN_LETTERS) return complain("Type the name of a company first, like Asian Paints or Apple.");

    submitted.current?.abort();
    const { signal } = (submitted.current = new AbortController());
    setIsSearching(true);
    try {
      let result = found?.query === query ? found : null;
      if (!result) {
        const answer = await searchStocks(query, signal);
        if (!answer.ok) return complain(asSentence(answer.message));
        result = { ...answer.data, query };
        answered.current = query;
        setFound(result);
      }
      const best = bestMatch(text, result);
      if (best) return open(best.ticker);
      if (result.matches.length > 0) {
        setIsOpen(true);
        setActive(0); // Enter again takes the first one
        input.current?.focus();
        return;
      }
      // The search knows only NSE, BSE and US companies. A ticker of another market can still be right.
      const other = parseTicker(text);
      if (other && (await getStock(other, signal)).ok) return open(other);
      complain("No company found. Check the spelling, or try a shorter part of the name.");
    } catch {
      // Something else was typed in the meantime.
    } finally {
      if (!signal.aborted) setIsSearching(false);
    }
  }

  function press(event: React.KeyboardEvent) {
    if (event.key === "Escape") setIsOpen(false);
    if ((event.key !== "ArrowDown" && event.key !== "ArrowUp") || matches.length === 0) return;
    event.preventDefault(); // otherwise the cursor jumps to the start or the end of the text
    setIsOpen(true);
    const step = event.key === "ArrowDown" ? 1 : -1;
    // One place more than there are suggestions: after the last one comes the text itself.
    setActive(isShown ? ((active + 1 + step + matches.length + 1) % (matches.length + 1)) - 1 : 0);
  }

  return (
    <form onSubmit={submit} noValidate role="search">
      <label htmlFor={id} className="mb-2 block font-medium">
        {label}
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative grow">
          <Input
            ref={input}
            id={id}
            role="combobox"
            aria-expanded={isShown}
            aria-controls={`${id}-list`}
            aria-autocomplete="list"
            aria-activedescendant={isShown && active >= 0 ? `${id}-${active}` : undefined}
            aria-invalid={error !== null}
            aria-describedby={`${id}-help`}
            value={text}
            placeholder="Asian Paints"
            maxLength={MAX_LETTERS}
            autoComplete="off"
            autoCorrect="off"
            spellCheck={false}
            enterKeyHint="search"
            onChange={(event) => type(event.target.value)}
            onKeyDown={press}
            onFocus={() => setIsOpen(true)}
            onBlur={() => setIsOpen(false)}
            className="h-13 bg-card px-4 text-lg md:text-lg dark:bg-card"
          />
          {isShown && (
            <div
              onPointerDown={(event) => event.preventDefault()} // the text box keeps the focus, so the list stays open
              className={cn(
                "absolute inset-x-0 z-20 animate-in overflow-hidden rounded-lg border bg-popover shadow-lg duration-150 fade-in",
                opensUp ? "bottom-full mb-2" : "top-full mt-2",
              )}
            >
              {found?.is_guess && <p className="border-b px-4 py-2.5 text-sm text-muted-foreground">Did you mean one of these?</p>}
              <ul id={`${id}-list`} role="listbox" aria-label="Companies" className="max-h-88 overflow-y-auto">
                {matches.map((match, index) => (
                  <li
                    key={match.ticker}
                    id={`${id}-${index}`}
                    role="option"
                    aria-selected={index === active}
                    ref={(item) => {
                      if (item && index === active) item.scrollIntoView({ block: "nearest" });
                    }}
                    onClick={() => open(match.ticker)}
                    className="flex min-h-14 cursor-pointer items-center justify-between gap-3 px-4 py-2 hover:bg-accent aria-selected:bg-accent aria-selected:shadow-[inset_3px_0_var(--primary)]"
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-medium">{match.name}</span>
                      <span className="block truncate font-mono text-sm text-muted-foreground">{match.ticker}</span>
                    </span>
                    <span className="shrink-0 rounded-sm border border-input px-1.5 py-0.5 text-xs font-medium">{exchangeName(match.exchange)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <span role="status" className="sr-only">
            {isShown && `${found?.is_guess ? "Similar names: " : ""}${matches.length} ${matches.length === 1 ? "company" : "companies"}. Use the arrow keys.`}
          </span>
        </div>
        <Button
          type="submit"
          aria-disabled={isSearching}
          className="h-13 gap-2 px-6 text-base font-semibold [&_svg]:transition-transform hover:[&_svg]:translate-x-0.5"
        >
          Look up stock
          {isSearching ? <LoaderCircleIcon className="animate-spin" /> : <ArrowRightIcon />}
        </Button>
      </div>
      <p id={`${id}-help`} role="status" className={error ? "mt-2 text-sm text-destructive" : "mt-2 text-sm text-muted-foreground"}>
        {error ?? HELP}
      </p>
    </form>
  );
}
