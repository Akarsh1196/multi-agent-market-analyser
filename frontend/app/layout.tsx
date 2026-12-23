import type { Metadata, Viewport } from "next";
import { Schibsted_Grotesk, Spline_Sans_Mono } from "next/font/google";
import Link from "next/link";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme";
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
      <body className="flex min-h-dvh flex-col">
        <a href="#content" className="sr-only z-50 rounded-lg bg-primary text-primary-foreground focus:not-sr-only focus:absolute focus:px-4 focus:py-3 focus:top-2 focus:left-2">
          Skip to the content
        </a>
        <header className="border-b">
          <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
            <Link href="/" className="-mx-2 flex h-11 items-center gap-2.5 rounded-lg px-2 text-lg font-semibold tracking-tight">
              <Logo className="size-7" />
              Market Analyst
            </Link>
            <ThemeToggle />
          </div>
        </header>
        <main id="content" tabIndex={-1} className="mx-auto w-full max-w-6xl grow px-4 py-10 outline-none sm:px-6 sm:py-16">
          {children}
        </main>
        {/* Sticky, so the disclaimer is on the screen at all times. */}
        <footer className="sticky bottom-0 z-30 border-t bg-background px-4 py-2.5 text-center text-sm">
          For research and learning only. Not financial advice.
        </footer>
      </body>
    </html>
  );
}
