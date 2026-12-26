import type { Metadata, Viewport } from "next";
import { Schibsted_Grotesk, Spline_Sans_Mono } from "next/font/google";
import Link from "next/link";
import { Suspense } from "react";
import { BarSearch } from "@/components/bar-search";
import { Logo } from "@/components/logo";
import { Scene } from "@/components/scene";
import { SkipLink } from "@/components/skip-link";
import { ThemeToggle } from "@/components/theme";
import { WakeNotice } from "@/components/wake-notice";
import { IS_DEMO } from "@/lib/demo";
import "./globals.css";

// next/font copies the fonts to our own server when the site is built, so visitors never contact Google.
const sans = Schibsted_Grotesk({ variable: "--font-schibsted", subsets: ["latin"] });
const mono = Spline_Sans_Mono({ variable: "--font-spline-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "Market Analyst", template: "%s | Market Analyst" },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6fafa" },
    { media: "(prefers-color-scheme: dark)", color: "#0b1518" },
  ],
};

// Runs before the first paint, so a dark page never flashes white. It holds no data from outside.
const SET_THEME = `try{var t=localStorage.getItem("theme");if(t?t==="dark":matchMedia("(prefers-color-scheme:dark)").matches)document.documentElement.classList.add("dark")}catch(e){}`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // The script above changes the class before React starts, so React must not complain about it.
    <html lang="en" className={`${sans.variable} ${mono.variable} antialiased`} suppressHydrationWarning>
      <head>
        {/* Not in metadata: there it would wait for the title of the stock and come after the page. */}
        <meta name="description" content="Five AI agents study one stock and a sixth writes the report. For research and learning only." />
        <script dangerouslySetInnerHTML={{ __html: SET_THEME }} />
      </head>
      <body className="flex min-h-dvh flex-col px-3 pt-3 sm:px-6 lg:px-12.5 window:h-dvh window:pt-5">
        <Scene />
        <SkipLink />
        <header className="glass-bar relative z-40 mx-auto grid w-full max-w-345 grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 rounded-[1.875rem] px-2 py-1.5 md:grid-cols-[minmax(max-content,1fr)_minmax(0,26rem)_minmax(max-content,1fr)]">
          <Link href="/" className="flex h-11 w-fit items-center gap-2.5 rounded-full pr-3 pl-1 font-semibold tracking-tight">
            <span className="grid size-10 place-items-center rounded-full bg-(--raised) shadow-sm">
              <Logo className="size-6.5" />
            </span>
            Market Analyst
          </Link>
          <div className="max-md:order-last max-md:col-span-2">
            <Suspense fallback={null}>
              <BarSearch />
            </Suspense>
          </div>
          <div className="justify-self-end">
            <ThemeToggle />
          </div>
        </header>
        {IS_DEMO && <WakeNotice />}
        <main id="content" tabIndex={-1} className="mx-auto mt-3 w-full max-w-345 grow pb-32 outline-none window:pb-0">
          {children}
        </main>
        {/* On the screen at all times, always under the dock. */}
        <footer className="fixed inset-x-0 bottom-0 z-20 flex justify-center bg-(--surface) pb-[env(safe-area-inset-bottom)] text-xs font-medium window:bottom-3.5 window:bg-transparent">
          <p className="py-2 window:glass-bar window:rounded-full window:px-3.5 window:py-1">
            {IS_DEMO ? "Made-up data, for learning only." : "For research and learning only."} Not financial advice.
          </p>
        </footer>
      </body>
    </html>
  );
}
