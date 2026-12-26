import { afterEach, beforeEach, expect, test, vi } from "vitest";

const HEALTHY = { status: "ok", mode: "demo" };
const fetch = vi.fn<(url: string, options: RequestInit) => Promise<Response>>();
const sleeping = async () => {
  throw new TypeError("Failed to fetch"); // what a browser says when the answer is not from our API
};

beforeEach(() => {
  vi.useFakeTimers();
  vi.resetModules();
  fetch.mockReset();
  vi.stubGlobal("fetch", fetch);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

async function load(demo: string) {
  vi.stubEnv("NEXT_PUBLIC_DEMO", demo);
  return { ...(await import("./api")), ...(await import("./server-wait")) };
}

test("the demo waits for a sleeping server and says so", async () => {
  const { wakeServer, isServerSlow, onServerWait } = await load("1");
  const told = vi.fn();
  onServerWait(told);
  fetch.mockImplementation(sleeping);
  const answer = wakeServer(new AbortController().signal);
  await vi.advanceTimersByTimeAsync(3_900);
  expect(isServerSlow()).toBe(false);
  await vi.advanceTimersByTimeAsync(56_000);
  expect(isServerSlow()).toBe(true);
  fetch.mockImplementation(async () => Response.json(HEALTHY));
  await vi.advanceTimersByTimeAsync(2_000);
  expect(await answer).toEqual({ ok: true, data: HEALTHY });
  expect(isServerSlow()).toBe(false);
  expect(told).toHaveBeenCalledTimes(2);
});

test("a page of the host instead of our answer also means that the server is not ready", async () => {
  const { wakeServer } = await load("1");
  fetch.mockImplementationOnce(async () => new Response("<html>starting</html>", { status: 503 }));
  fetch.mockImplementation(async () => Response.json(HEALTHY));
  const answer = wakeServer(new AbortController().signal);
  await vi.advanceTimersByTimeAsync(2_000);
  expect((await answer).ok).toBe(true);
});

test("the demo gives up after 100 seconds", async () => {
  const { wakeServer, isServerSlow } = await load("1");
  fetch.mockImplementation(sleeping);
  const answer = wakeServer(new AbortController().signal);
  await vi.advanceTimersByTimeAsync(100_000);
  expect(await answer).toMatchObject({ ok: false, status: 0 });
  expect(isServerSlow()).toBe(false);
});

test("a real error of our API is shown at once", async () => {
  const { getStock } = await load("1");
  fetch.mockImplementation(async () => Response.json({ detail: "try later" }, { status: 503 }));
  expect(await getStock("BRIND.DEM", new AbortController().signal)).toEqual({ ok: false, status: 503, message: "try later" });
  expect(fetch).toHaveBeenCalledTimes(1);
});

test("nobody waits any more after the visitor left the page", async () => {
  const { wakeServer, isServerSlow } = await load("1");
  fetch.mockImplementation(sleeping);
  const controller = new AbortController();
  const answer = expect(wakeServer(controller.signal)).rejects.toThrow();
  await vi.advanceTimersByTimeAsync(5_000);
  controller.abort();
  await vi.advanceTimersByTimeAsync(2_000);
  await answer;
  const asked = fetch.mock.calls.length;
  await vi.advanceTimersByTimeAsync(20_000);
  expect(fetch).toHaveBeenCalledTimes(asked);
  expect(isServerSlow()).toBe(false);
});

test("the normal website asks only once", async () => {
  const { wakeServer } = await load("");
  fetch.mockImplementation(sleeping);
  expect(await wakeServer(new AbortController().signal)).toMatchObject({ ok: false, status: 0 });
  expect(fetch).toHaveBeenCalledTimes(1);
});
