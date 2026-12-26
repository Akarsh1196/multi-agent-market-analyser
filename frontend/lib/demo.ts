/**
 * The public demo shows only made-up companies, because Yahoo's data is for personal use.
 * Set NEXT_PUBLIC_DEMO=1 when the site is built, and start the API with API_MODE=demo.
 */
export const IS_DEMO = process.env.NEXT_PUBLIC_DEMO === "1";

/** All of them have a saved report, so they also work without the LLM. The demo ones are in demo/companies.py. */
export const EXAMPLES = IS_DEMO ? ["BRIND.DEM", "QUORV.DEM", "NIMBR.DEM"] : ["TCS.NS", "HDFCBANK.NS", "JPM"];

/** Names for the help texts of the search box. */
export const SEARCH_WORDS = IS_DEMO ? { name: "Brindlewick", other: "Nimbrel", ticker: "QUORV.DEM" } : { name: "Asian Paints", other: "Apple", ticker: "AAPL" };
