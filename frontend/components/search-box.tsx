"use client";

import { ArrowRightIcon, LoaderCircleIcon, SearchIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getStock, type Matches, searchStocks } from "@/lib/api";
import { IS_DEMO, SEARCH_WORDS } from "@/lib/demo";
import { asSentence, exchangeName } from "@/lib/format";
import { wantReport } from "@/lib/report";
import { bestMatch, cleanQuery, fullTicker, MAX_LETTERS, MIN_LETTERS } from "@/lib/search";
import { parseTicker, stockPath } from "@/lib/ticker";
import { cn } from "@/lib/utils";

const PAUSE_MS = 250; // it searches when the typing pauses, not for every letter
const HELP = IS_DEMO
  ? "Type any name to see the three companies of this demo."
  : `Type a name like ${SEARCH_WORDS.name}, or a ticker like ${SEARCH_WORDS.ticker}. Enter opens the best match.`;

type Found = Matches & { query: string };
type SearchBoxProps = {
  isSmall?: boolean;
  label?: string;
  /** What to do with the chosen stock. Without it, its page opens and its report starts. */
  onChoose?: (ticker: string) => void;
};

/** Text box with suggestions, built like the "combobox" pattern of the WAI-ARIA guide. The small one is in the top bar. */
export function SearchBox({ isSmall = false, label = "Company name or ticker", onChoose }: SearchBoxProps) {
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
    // The box in the top bar stays on the screen, so it is made ready for the next search.
    type("");
    setFound(null);
    answered.current = null;
    setIsOpen(false);
    if (onChoose) return onChoose(ticker);
    wantReport(ticker);
    router.push(stockPath(ticker));
    document.getElementById("content")?.focus({ preventScroll: true });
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
    if (query.length < MIN_LETTERS) return complain(`Type the name of a company first, like ${SEARCH_WORDS.name} or ${SEARCH_WORDS.other}.`);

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

  const Icon = isSearching ? LoaderCircleIcon : ArrowRightIcon;
  return (
    <form onSubmit={submit} noValidate role="search" aria-label={isSmall ? "Look up another stock" : label} className="relative">
      <label htmlFor={id} className={isSmall ? "sr-only" : "mb-2.5 block font-medium"}>
        {isSmall ? "Look up another stock" : label}
      </label>
      <div className="relative">
        <SearchIcon aria-hidden="true" className={cn("pointer-events-none absolute top-1/2 -translate-y-1/2 text-muted-foreground", isSmall ? "left-3.5 size-4" : "left-5 size-5")} />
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
          placeholder={isSmall ? "Look up another stock" : SEARCH_WORDS.name}
          maxLength={MAX_LETTERS}
          autoComplete="off"
          autoCorrect="off"
          spellCheck={false}
          enterKeyHint="search"
          onChange={(event) => type(event.target.value)}
          onKeyDown={press}
          onFocus={() => setIsOpen(true)}
          onBlur={() => setIsOpen(false)}
          className={cn(
            "rounded-full border-input/60 bg-(--inner) shadow-[inset_0_1px_2px_color-mix(in_oklab,var(--shade)_10%,transparent)] dark:bg-(--inner)",
            isSmall ? "h-11 pr-12 pl-10 text-base md:text-sm" : "h-15 bg-(--raised) pr-16 pl-13 text-lg sm:pr-48 md:text-lg dark:bg-(--raised)",
          )}
        />
        <Button
          type="submit"
          aria-label={onChoose ? "Choose stock" : "Look up stock"}
          aria-disabled={isSearching}
          variant={isSmall ? "ghost" : "default"}
          className={cn(
            "absolute top-1/2 -translate-y-1/2 text-base font-semibold active:not-aria-[haspopup]:-translate-y-1/2 [&_svg]:transition-transform hover:[&_svg]:translate-x-0.5",
            isSmall ? "right-1 size-9 p-0" : "right-2 h-11 gap-2 px-3.5 sm:px-5",
          )}
        >
          {!isSmall && <span className="max-sm:hidden">{onChoose ? "Choose stock" : "Look up stock"}</span>}
          <Icon className={cn(isSearching && "animate-spin")} />
        </Button>
        {isShown && (
          <div
            onPointerDown={(event) => event.preventDefault()} // the text box keeps the focus, so the list stays open
            className="absolute inset-x-0 top-full z-20 mt-2 animate-in overflow-hidden rounded-panel border bg-popover text-popover-foreground shadow-xl duration-150 fade-in"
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
      </div>
      <span role="status" className="sr-only">
        {isShown && `${found?.is_guess ? "Similar names: " : ""}${matches.length} ${matches.length === 1 ? "company" : "companies"}. Use the arrow keys.`}
      </span>
      <p
        id={`${id}-help`}
        role="status"
        className={cn(
          "text-sm",
          error ? "text-destructive" : isSmall ? "sr-only" : "text-muted-foreground",
          // In the top bar there is no room for a line of help, so a message hangs under the box.
          isSmall && error ? "absolute inset-x-0 top-full z-20 mt-2 rounded-panel border bg-popover px-4 py-3 shadow-xl" : !isSmall && "mt-2.5",
        )}
      >
        {error ?? HELP}
      </p>
    </form>
  );
}
