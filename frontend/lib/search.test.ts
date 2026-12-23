import { readFileSync } from "node:fs";
import { expect, test } from "vitest";
import type { Matches } from "./api";
import { bestMatch, cleanQuery, fullTicker, MAX_LETTERS, MIN_LETTERS, nameFromTicker } from "./search";

const [nse, bse, us] = [
  { ticker: "FAKE.NS", name: "Fake Ltd", exchange: "NSI" },
  { ticker: "FAKE.BO", name: "Fake Ltd", exchange: "BSE" },
  { ticker: "FKE", name: "Fake Ltd", exchange: "NYQ" },
];
const found = (matches: Matches["matches"], is_guess = false): Matches => ({ matches, is_guess });

test("Enter opens the best match, but never a guess", () => {
  expect(bestMatch("fake", found([nse, bse, us]))).toBe(nse);
  expect(bestMatch("faek", found([nse, bse], true))).toBeNull();
  expect(bestMatch("fake", found([]))).toBeNull();
});

test("a ticker that was typed exactly wins", () => {
  expect(bestMatch(" fke ", found([nse, bse, us]))).toBe(us);
  expect(bestMatch("fke", found([nse, us], true))).toBe(us);
});

test("only a ticker with its ending is opened without a search", () => {
  expect(fullTicker("tcs.ns")).toBe("TCS.NS");
  for (const text of ["tcs", "apple", "apple inc.", "../x.ns", ""]) expect(fullTicker(text)).toBeNull();
});

test("small differences are the same search", () => {
  expect(cleanQuery("  Asian   PAINTS ")).toBe("asian paints");
  expect(nameFromTicker("ASIANPAINTS.NS")).toBe("asianpaints");
});

test("the limits are the same as in Python", () => {
  const python = readFileSync(new URL("../../tools/search.py", import.meta.url), "utf8");
  expect(python).toContain(`MIN_LETTERS, MAX_LETTERS = ${MIN_LETTERS}, ${MAX_LETTERS}\n`);
});
