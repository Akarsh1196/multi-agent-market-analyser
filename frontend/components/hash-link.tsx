"use client";

import type { ComponentProps, MouseEvent } from "react";
import { openHash } from "@/lib/view";

/** A link to another part of the same report, for example #risk. */
export function HashLink({ href, ...props }: ComponentProps<"a"> & { href: `#${string}` }) {
  function open(event: MouseEvent) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return; // a new tab or window
    event.preventDefault();
    openHash(href);
  }
  return <a href={href} onClick={open} {...props} />;
}
