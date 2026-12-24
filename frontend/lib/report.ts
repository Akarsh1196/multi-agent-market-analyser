/** Follows one live report. api/jobs.py describes the messages: data, agent (six times), then report or failed. */
import { AGENT_IDS, type AgentId, ANALYSTS } from "./agents";
import { type Answer, messagesUrl, type StartedReport, startReport } from "./api";

export type AgentResult = {
  agent: AgentId;
  ok: boolean;
  output: ({ overview: string } & Record<string, unknown>) | null;
  error: string | null;
};
export type Source = { ok: boolean; source: string; fetched_at: string; data?: unknown };

export type LiveReport = {
  step: "idle" | "starting" | "running" | "done" | "stopped";
  /** Why it stopped. status is the HTTP status, or null if the report had already started. */
  problem: { status: number | null; message: string } | null;
  started: StartedReport | null;
  startedAt: number; // this browser's clock, to say how old the data is
  isConnected: boolean;
  sources: Partial<Record<AgentId, Source>> | null; // null until the data was fetched
  results: Partial<Record<AgentId, AgentResult>>;
  warnings: string[];
  /** The calculated numbers of each agent, and where the areas agree. Both arrive before the first text. */
  data: Record<string, unknown>;
  comparison: string[];
};

export type Change =
  | { type: "start" }
  | { type: "refused"; status: number; message: string }
  | { type: "started"; started: StartedReport; at: number }
  | { type: "connected" }
  | { type: "lost" } // the browser tries again by itself
  | { type: "gone" } // the browser gave up
  | { type: "message"; kind: MessageKind; content: unknown };

const MESSAGE_KINDS = ["data", "facts", "agent", "report", "failed"] as const; // "facts" is sent by a debate only
type MessageKind = (typeof MESSAGE_KINDS)[number];

export const IDLE: LiveReport = {
  step: "idle", problem: null, started: null, startedAt: 0, isConnected: false, sources: null, results: {}, warnings: [],
  data: {}, comparison: [],
};
export const STARTING: LiveReport = { ...IDLE, step: "starting" };

export function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function texts(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((text) => typeof text === "string") : [];
}

function isResult(value: unknown): value is AgentResult {
  if (!isObject(value) || !AGENT_IDS.includes(value.agent as AgentId)) return false;
  if (value.ok === true) return isObject(value.output) && typeof value.output.overview === "string";
  return value.ok === false && typeof value.error === "string";
}

function addResults(report: LiveReport, values: unknown[]): LiveReport["results"] {
  return values.filter(isResult).reduce((results, result) => ({ ...results, [result.agent]: result }), report.results);
}

function stop(report: LiveReport, status: number | null, message: string): LiveReport {
  return { ...report, step: "stopped", isConnected: false, problem: { status, message } };
}

/** What the page shows after each change. It has no side effects, so it can be tested without a browser. */
export function update(report: LiveReport, change: Change): LiveReport {
  switch (change.type) {
    case "start":
      return STARTING;
    case "refused":
      return stop(report, change.status, change.message);
    case "started":
      return { ...report, step: "running", started: change.started, startedAt: change.at };
    case "connected":
      return { ...report, isConnected: true };
    case "lost":
      return { ...report, isConnected: false };
    case "gone":
      return stop(report, null, "The connection ended before the report was finished.");
  }
  const { kind, content } = change;
  if (!isObject(content)) return report;
  if (kind === "data") {
    const sources = isObject(content.data) ? (content.data as LiveReport["sources"]) : {};
    const data = Object.fromEntries(Object.entries(sources!).map(([id, item]) => [id, isObject(item) ? item.data : null]));
    return { ...report, sources, data, comparison: texts(content.comparison) };
  }
  if (kind === "agent") return { ...report, results: addResults(report, [content]) };
  if (kind === "failed") {
    return stop(report, null, typeof content.error === "string" ? content.error : "The report failed.");
  }
  if (kind !== "report") return report;
  const analysts = isObject(content.agents) ? Object.values(content.agents) : [];
  return {
    ...report,
    step: "done",
    results: addResults(report, [...analysts, content.manager]),
    warnings: texts(content.warnings),
    data: isObject(content.data) ? content.data : report.data,
    comparison: Array.isArray(content.comparison) ? texts(content.comparison) : report.comparison,
  };
}

export type AgentStatus = "waiting" | "working" | "done" | "failed" | "unfinished";

export function statusOf(id: AgentId, report: LiveReport): AgentStatus {
  const result = report.results[id];
  if (result) return result.ok ? "done" : "failed";
  if (report.step === "stopped" || report.step === "done") return "unfinished";
  // The analysts start together when the data is there. The Manager needs all five.
  const canWork = id === "manager" ? ANALYSTS.every((agent) => report.results[agent.id]) : report.sources !== null;
  return canWork ? "working" : "waiting";
}

export function countFinished(report: LiveReport) {
  return Object.keys(report.results).length;
}

export function countFailed(report: LiveReport) {
  return Object.values(report.results).filter((result) => !result.ok).length;
}

/** "agent failed: ..." means that the last answer broke one of our rules. It had two tries, so nothing is shown. */
export function describeFailure(error: string): { label: string; text: string } {
  const rejected = /^agent failed: (.+)$/.exec(error);
  if (rejected) {
    // Only the first sentence is about what went wrong. The rest was advice for the LLM's second try.
    const reason = rejected[1].split(". ")[0].replace(/^do not /, "it must not ");
    return { label: "Rejected", text: `Its last answer broke one of our checks: ${reason}` };
  }
  return { label: error.startsWith("not enough data") ? "No data" : "Could not run", text: error };
}

/** Python's warning about a lost agent repeats the error meant for the LLM. This says it for a reader. */
export function describeWarning(warning: string): string {
  const [, agent, error] = /^(The \w+ agent) could not run: (agent failed: .+)$/.exec(warning) ?? [];
  return error ? `${agent} has no explanation. ${describeFailure(error).text}` : warning;
}

type Start = (signal: AbortSignal) => Promise<Answer<StartedReport>>;

/** Starts a report or a debate and tells onChange about everything that happens. Returns a function that stops listening. */
export function follow(start: Start, onChange: (change: Change) => void): () => void {
  const controller = new AbortController();
  let source: EventSource | undefined;

  function listen(started: StartedReport) {
    const stream = new EventSource(messagesUrl(started.id));
    source = stream;
    stream.onopen = () => onChange({ type: "connected" });
    // After a lost connection the browser comes back by itself and says which message it had last.
    stream.onerror = () => onChange({ type: stream.readyState === EventSource.CLOSED ? "gone" : "lost" });
    for (const kind of MESSAGE_KINDS) {
      stream.addEventListener(kind, (event) => {
        // Closed first: otherwise the browser would reconnect after the last message.
        if (kind === "report" || kind === "failed") stream.close();
        let content: unknown = null;
        try {
          content = JSON.parse(event.data);
        } catch {} // update() ignores it
        onChange({ type: "message", kind, content });
      });
    }
  }

  start(controller.signal).then(
    (answer) => {
      if (controller.signal.aborted) return;
      if (!answer.ok) return onChange({ type: "refused", status: answer.status, message: answer.message });
      onChange({ type: "started", started: answer.data, at: Date.now() });
      listen(answer.data);
    },
    () => {}, // it only throws when we stopped it ourselves
  );
  return () => {
    controller.abort();
    source?.close();
  };
}

export function followReport(ticker: string, onChange: (change: Change) => void) {
  return follow((signal) => startReport(ticker, signal), (change) => {
    if (change.type === "refused" || change.type === "started") wanted = null;
    onChange(change);
  });
}

/**
 * The stock that the visitor has just searched for on this site. Its report starts at once. A page that is opened
 * from a link or loaded again shows a button instead, because the reports per day are limited.
 */
let wanted: string | null = null;

export function wantReport(ticker: string) {
  wanted = ticker;
}

export function isWanted(ticker: string) {
  return wanted === ticker;
}
