"use client";

import { MoonIcon, SunIcon } from "lucide-react";
import { Button } from "@/components/ui/button";

const KEY = "theme";

/** Both icons are on the page and CSS shows the right one, so nothing flickers while the page loads. */
export function ThemeToggle() {
  function change() {
    // The whole page fades at once. A browser that cannot do that switches without a fade.
    if (document.startViewTransition) document.startViewTransition(toggle);
    else toggle();
  }

  function toggle() {
    const isDark = document.documentElement.classList.toggle("dark");
    try {
      localStorage.setItem(KEY, isDark ? "dark" : "light");
    } catch {
      // Storage can be blocked. The switch still works until the page is reloaded.
    }
  }

  return (
    <Button variant="ghost" size="icon" className="size-11" onClick={change} aria-label="Switch between dark and light mode">
      <MoonIcon className="size-5 dark:hidden" />
      <SunIcon className="hidden size-5 dark:block" />
    </Button>
  );
}
