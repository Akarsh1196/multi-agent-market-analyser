import { readFileSync } from "node:fs";
import { afterEach, expect, test, vi } from "vitest";
import { getStock } from "./api";
import { asSentence, describeAge, exchangeName } from "./format";
import { parseTicker, stockPath, TICKER_PATTERN, tickerFromPath } from "./ticker";

afterEach(() => vi.unstubAllGlobals());

test("the ticker rule is the same as in Python", () => {
  const python = readFileSync(new URL("../../tools/ticker.py", import.meta.url), "utf8");
  const rule = /TICKER_PATTERN = re\.compile\(r"(.+)"\)/.exec(python)?.[1];
  expect(TICKER_PATTERN.source).toBe(`^${rule}$`);
});

test("tickers are cleaned, and anything strange is refused", () => {
  expect(parseTicker("  tcs.ns ")).toBe("TCS.NS");
  for (const text of ["", "   ", "<script>", "../health", "TCS NS", "TCS.NS\nAAPL", "A".repeat(30)]) {
    expect(parseTicker(text)).toBeNull();
  }
});

test("a ticker survives the way into the address and back", () => {
  expect(stockPath("M&M.NS")).toBe("/stock/M%26M.NS");
  expect(tickerFromPath("M%26M.NS")).toBe("M&M.NS");
  expect(tickerFromPath("%E0%A4%A")).toBeNull();
  expect(tickerFromPath("..%2Fhealth")).toBeNull();
});

test("the age is readable", () => {
  const now = Date.parse("2026-01-10T12:00:00Z");
  expect(describeAge("2026-01-10T11:59:40Z", now)).toBe("just now");
  expect(describeAge("2026-01-10T11:59:00Z", now)).toBe("1 minute ago");
  expect(describeAge("2026-01-10T09:30:00Z", now)).toBe("2 hours ago");
  expect(describeAge("2026-01-07T12:00:00Z", now)).toBe("3 days ago");
  expect(describeAge("soon", now)).toBe("at an unknown time");
});

test("texts from the API become sentences, and unknown exchanges stay as they are", () => {
  expect(asSentence("not enough data: ticker not found")).toBe("Not enough data: ticker not found.");
  expect(asSentence("")).toBe("");
  expect([exchangeName("NSI"), exchangeName("XYZ")]).toEqual(["NSE", "XYZ"]);
});

function answerWith(respond: () => Promise<Response>) {
  const fetch = vi.fn<(url: string) => Promise<Response>>(respond);
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
const signal = () => new AbortController().signal;

test("a good answer holds the data, and the ticker is encoded", async () => {
  const fetch = answerWith(async () => Response.json({ name: "Fake Motors" }));
  expect(await getStock("M&M.NS", signal())).toEqual({ ok: true, data: { name: "Fake Motors" } });
  expect(fetch.mock.calls[0][0]).toMatch(/\/api\/stocks\/M%26M\.NS$/);
});

test("a refusal keeps its status and reason", async () => {
  answerWith(async () => Response.json({ detail: "too many requests" }, { status: 429 }));
  expect(await getStock("FAKE", signal())).toEqual({ ok: false, status: 429, message: "too many requests" });
  answerWith(async () => Response.json({ detail: [{ odd: 1 }] }, { status: 500 }));
  expect(await getStock("FAKE", signal())).toEqual({ ok: false, status: 500, message: "Something went wrong." });
});

test("no server, or a page that is not JSON, is one clear error", async () => {
  for (const respond of [async () => Promise.reject(new TypeError("failed")), async () => new Response("<html>")]) {
    answerWith(respond);
    expect(await getStock("FAKE", signal())).toMatchObject({ ok: false, status: 0 });
  }
});

test("a visitor who left gets no error message", async () => {
  const controller = new AbortController();
  controller.abort();
  answerWith(async () => Promise.reject(new DOMException("stopped", "AbortError")));
  await expect(getStock("FAKE", controller.signal)).rejects.toThrow("stopped");
});
