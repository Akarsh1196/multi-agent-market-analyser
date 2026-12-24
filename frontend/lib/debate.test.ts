import { afterEach, expect, test, vi } from "vitest";
import { startDebate } from "./api";
import { type Debate, NO_DEBATE, updateDebate } from "./debate";
import { type Change, IDLE, update } from "./report";

const FACTS = [
  { number: 1, area: "risk", text: "Volatility: 30.00%" },
  { number: 2, area: "headline", text: "It won an order", date: "2026-12-01", url: "javascript:alert(1)", publisher: "Paper" },
];
const SIDE = { arguments: [{ claim: "It swings.", facts: [1] }], weak_spot: { claim: "An order.", facts: [2] } };
const VERDICT = { stronger: "bear", reason: "Figures.", bull_point: "a", bear_point: "b", unknown: "c" };
const good = (agent: string, output: unknown = SIDE) => ({ agent, ok: true, output, error: null });
const message = (kind: "facts" | "agent" | "report" | "failed" | "data", content: unknown): Change => ({ type: "message", kind, content });
const STARTED = { id: "d", ticker: "FAKE", company: "Fake", mode: "replay" as const, started_at: "", reused: false };
const BEGIN: Change[] = [{ type: "start" }, { type: "started", started: STARTED, at: 1 }, message("facts", { facts: FACTS })];
const play = (...changes: Change[]) => changes.reduce<Debate>(updateDebate, NO_DEBATE);

afterEach(() => vi.unstubAllGlobals());

test("a debate fills in side by side, and the last message brings everything", () => {
  const begun = play(...BEGIN);
  expect([begun.step, begun.isReplay, begun.bull, begun.facts.length]).toEqual(["running", true, null, 2]);
  const one = updateDebate(begun, message("agent", good("bear")));
  expect([one.bear?.output?.arguments[0].facts, one.bull]).toEqual([[1], null]);
  const done = updateDebate(one, message("report", { facts: FACTS, bull: good("bull"), bear: good("bear"), manager: good("manager", VERDICT), first: "bear" }));
  expect([done.step, done.first, done.manager?.output?.stronger, done.bull?.output?.weakSpot.claim]).toEqual(["done", "bear", "bear", "An order."]);
});

test("a headline keeps its source, but never a dangerous link", () => {
  const [figure, headline] = play(...BEGIN).facts;
  expect(figure.headline).toBeNull();
  expect(headline.headline).toMatchObject({ publisher: "Paper", url: null });
});

test("a failed side keeps its reason, and strange content is ignored", () => {
  const failed = play(...BEGIN, message("agent", { agent: "bull", ok: false, output: null, error: "agent failed: x" }));
  expect(failed.bull).toEqual({ output: null, error: "agent failed: x" });
  const start = play(...BEGIN);
  const strange = [null, "text", good("news"), good("bull", null), good("bull", { arguments: [], weak_spot: SIDE.weak_spot }), good("bull", { arguments: [{ claim: 3 }] }),
    good("manager", { ...VERDICT, stronger: "buy" }), good("manager", { ...VERDICT, reason: 1 }), good("__proto__")];
  for (const content of strange) expect(updateDebate(start, message("agent", content))).toEqual(start);
  expect(play(...BEGIN, message("facts", { facts: [null, { number: "1" }] })).facts).toEqual([]);
});

test("a refusal and a broken debate say why, and a new start forgets it", () => {
  const refused = play({ type: "start" }, { type: "refused", status: 429, message: "later" });
  expect([refused.step, refused.problem]).toEqual(["stopped", { status: 429, message: "later" }]);
  expect(play(...BEGIN, message("failed", { error: "the debate failed" })).problem?.message).toBe("the debate failed");
  expect(play(...BEGIN, { type: "gone" }).step).toBe("stopped");
  expect(updateDebate(refused, { type: "start" })).toEqual({ ...NO_DEBATE, step: "starting" });
});

test("a report ignores the facts of a debate", () => {
  expect(update({ ...IDLE, step: "running" }, message("facts", { facts: FACTS })).step).toBe("running");
});

test("the debate is started for one report, without a body", async () => {
  const fetch = vi.fn<(url: string, options: RequestInit) => Promise<Response>>(async () => Response.json(STARTED, { status: 202 }));
  vi.stubGlobal("fetch", fetch);
  expect((await startDebate("a/b", new AbortController().signal)).ok).toBe(true);
  expect(fetch.mock.calls[0][0]).toMatch(/\/api\/reports\/a%2Fb\/debate$/);
  expect([fetch.mock.calls[0][1].method, fetch.mock.calls[0][1].body]).toEqual(["POST", undefined]);
});
