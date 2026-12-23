import { readFileSync } from "node:fs";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { AGENT_IDS } from "./agents";
import type { StartedReport } from "./api";
import {
  type Change, countFailed, countFinished, describeFailure, describeWarning, followReport, IDLE, isWanted, type LiveReport, STARTING, statusOf, update, wantReport,
} from "./report";

const STARTED: StartedReport = {
  id: "abc", ticker: "FAKE.NS", company: "Fake Motors", mode: "replay", started_at: "2026-01-01T00:00:00Z", reused: false,
};
const good = (agent: string) => ({ agent, ok: true, output: { overview: `About ${agent}.` }, error: null });
const bad = (agent: string, error = "not enough data: no prices") => ({ agent, ok: false, output: null, error });
const message = (kind: "data" | "agent" | "report" | "failed", content: unknown): Change => ({ type: "message", kind, content });
const play = (...changes: Change[]) => changes.reduce<LiveReport>(update, STARTING);
const BEGIN: Change[] = [{ type: "started", started: STARTED, at: 5 }, { type: "connected" }, message("data", { data: { news: { data: { found: 3 } }, risk: { data: null } }, comparison: ["They agree"] })];
const ANALYSTS = AGENT_IDS.slice(0, 5);

test("the agents have the same names as in Python", () => {
  const python = readFileSync(new URL("../../agents/team.py", import.meta.url), "utf8");
  const names = /RUNNERS = \{([^}]+)\}/.exec(python)![1].match(/"(\w+)"/g)!.map((name) => name.slice(1, -1));
  expect([...ANALYSTS].sort()).toEqual(names.sort());
});

test("the agents wait for the data, then work, and the Manager waits for all five", () => {
  const before = play(BEGIN[0]);
  expect(AGENT_IDS.map((id) => statusOf(id, before))).toEqual(Array(6).fill("waiting"));
  const four = play(...BEGIN, ...ANALYSTS.slice(0, 3).map((id) => message("agent", good(id))), message("agent", bad(ANALYSTS[3])));
  expect(AGENT_IDS.map((id) => statusOf(id, four))).toEqual(["done", "done", "done", "failed", "working", "waiting"]);
  expect([countFinished(four), countFailed(four)]).toEqual([4, 1]);
  const five = update(four, message("agent", good(ANALYSTS[4])));
  expect(statusOf("manager", five)).toBe("working");
});

test("the figures and the comparison arrive before the first text", () => {
  const report = play(...BEGIN);
  expect([report.data, report.comparison, countFinished(report)]).toEqual([{ news: { found: 3 }, risk: null }, ["They agree"], 0]);
  const done = update(report, message("report", { data: { news: { found: 4 } }, comparison: [] }));
  expect([done.data, done.comparison]).toEqual([{ news: { found: 4 } }, []]);
  for (const content of [{}, { data: "text", comparison: 5 }, { data: { news: null } }]) {
    expect(play(BEGIN[0], message("data", content)).comparison).toEqual([]);
  }
});

test("the last message fills in everything, also an agent whose own message was missed", () => {
  const agents = Object.fromEntries(ANALYSTS.map((id) => [id, good(id)]));
  const done = play(...BEGIN, message("report", { agents, manager: good("manager"), warnings: ["The news is old.", 3] }));
  expect([done.step, countFinished(done), done.warnings]).toEqual(["done", 6, ["The news is old."]]);
});

test("strange content is ignored and never breaks the page", () => {
  const start = play(...BEGIN);
  const strange = [null, "text", [], good("hacker"), { agent: "news", ok: true, output: null }, { agent: "news", ok: false }];
  for (const content of strange) expect(update(start, message("agent", content)).results).toEqual({});
  expect(play(...BEGIN, message("report", {})).step).toBe("done");
});

test("a report that breaks keeps the finished agents and says that the others are unfinished", () => {
  const failed = play(...BEGIN, message("agent", good("news")), message("failed", { error: "the report failed (ValueError)" }));
  expect([failed.step, failed.problem]).toEqual(["stopped", { status: null, message: "the report failed (ValueError)" }]);
  expect([statusOf("news", failed), statusOf("risk", failed)]).toEqual(["done", "unfinished"]);
  expect(update(failed, { type: "start" })).toEqual(STARTING);
});

test("a refusal keeps its status, and a lost connection is not the end", () => {
  expect(update(STARTING, { type: "refused", status: 429, message: "later" }).problem).toEqual({ status: 429, message: "later" });
  const lost = play(...BEGIN, { type: "lost" });
  expect([lost.step, lost.isConnected]).toEqual(["running", false]);
  expect(update(lost, { type: "connected" }).isConnected).toBe(true);
  expect(update(lost, { type: "gone" }).step).toBe("stopped");
});

test("a rejected answer is explained differently from missing data", () => {
  expect(describeFailure("agent failed: it used the figure 40").label).toBe("Rejected");
  expect(describeFailure("agent failed: it used the figure 40.5, which is wrong. Do not calculate").text).toBe("Both of its answers broke one of our checks: it used the figure 40.5, which is wrong");
  expect(describeFailure('agent failed: do not say "cheap", it sounds like advice').text).toBe('Both of its answers broke one of our checks: it must not say "cheap", it sounds like advice');
  expect(describeWarning("The Risk agent could not run: agent failed: it used the figure 40, which is not in the facts. Do not calculate")).toBe(
    "The Risk agent has no explanation. Both of its answers broke one of our checks: it used the figure 40, which is not in the facts",
  );
  for (const same of ["The Risk agent could not run: no prices", "The news is old."]) expect(describeWarning(same)).toBe(same);
  expect(describeFailure("not enough data: only 25 days of prices").label).toBe("No data");
  expect(describeFailure("the LLM usage limit was reached").label).toBe("Could not run");
});

class FakeStream {
  static CLOSED = 2;
  static last: FakeStream;
  readyState = 1;
  onopen = () => {};
  onerror = () => {};
  listeners: Record<string, (event: { data: string }) => void> = {};
  constructor(public url: string) {
    FakeStream.last = this;
  }
  addEventListener(kind: string, listener: (event: { data: string }) => void) {
    this.listeners[kind] = listener;
  }
  close() {
    this.readyState = 2;
  }
}

beforeEach(() => vi.stubGlobal("EventSource", FakeStream));
afterEach(() => vi.unstubAllGlobals());

async function follow(response: () => Response) {
  const fetch = vi.fn<(url: string, options: RequestInit) => Promise<Response>>(async () => response());
  vi.stubGlobal("fetch", fetch);
  const changes: Change[] = [];
  const stop = followReport("FAKE.NS", (change) => changes.push(change));
  await vi.waitFor(() => expect(changes).not.toEqual([]));
  return { changes, stop, fetch };
}

test("a report is started once, followed, and closed after the last message", async () => {
  wantReport("FAKE.NS");
  const { changes, fetch } = await follow(() => Response.json(STARTED, { status: 202 }));
  expect([fetch.mock.calls[0][1].method, fetch.mock.calls[0][1].body]).toEqual(["POST", '{"ticker":"FAKE.NS"}']);
  expect(isWanted("FAKE.NS")).toBe(false); // so that it does not start again by itself
  const stream = FakeStream.last;
  expect(stream.url).toMatch(/\/api\/reports\/abc\/messages$/);
  stream.listeners.agent({ data: JSON.stringify(good("news")) });
  stream.listeners.agent({ data: "{broken" });
  expect([stream.readyState, update(IDLE, changes[1]).results.news?.ok]).toEqual([1, true]);
  stream.listeners.report({ data: "{}" });
  expect([stream.readyState, changes.length]).toEqual([2, 4]);
});

test("a short break is 'lost', and a refused reconnect is 'gone'", async () => {
  const { changes } = await follow(() => Response.json(STARTED, { status: 202 }));
  FakeStream.last.readyState = 0;
  FakeStream.last.onerror();
  FakeStream.last.readyState = 2;
  FakeStream.last.onerror();
  expect(changes.slice(1).map((change) => change.type)).toEqual(["lost", "gone"]);
});

test("a refusal opens no stream, and leaving the page closes it", async () => {
  FakeStream.last = undefined as unknown as FakeStream;
  const refused = await follow(() => Response.json({ detail: "too many" }, { status: 429 }));
  expect(refused.changes).toEqual([{ type: "refused", status: 429, message: "too many" }]);
  expect(FakeStream.last).toBeUndefined();
  const { stop } = await follow(() => Response.json(STARTED, { status: 202 }));
  stop();
  expect(FakeStream.last.readyState).toBe(2);
});
