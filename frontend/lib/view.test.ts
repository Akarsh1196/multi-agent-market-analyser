import { expect, test } from "vitest";
import { ANALYSTS } from "./agents";
import { readHash } from "./view";

test("the address opens the right part, and the name of an agent opens that agent", () => {
  expect(["", "#overview", "#price", "#agreement", "#agents", "#history", "#debate"].map((hash) => readHash(hash).view)).toEqual(["overview", "overview", "price", "agreement", "agents", "history", "agreement"]);
  for (const { id } of ANALYSTS) expect(readHash(`#${id}`)).toEqual({ view: "agents", agent: id });
});

test("a strange address opens the overview", () => {
  for (const hash of ["#", "#nothing", "#Price", "#__proto__", "#<script>"]) expect(readHash(hash)).toEqual({ view: "overview", agent: "news" });
});
