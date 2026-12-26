/** Knows whether a request takes so long that the visitor should be told why. */
export const SLOW_MS = 4_000;

let slow = 0;
const listeners = new Set<() => void>();

function change(by: number) {
  slow += by;
  listeners.forEach((tell) => tell());
}

/** Call it when a request starts, and call what it returns when the request is over. */
export function watchRequest(): () => void {
  let isSlow = false;
  const timer = setTimeout(() => {
    isSlow = true;
    change(1);
  }, SLOW_MS);
  return () => {
    clearTimeout(timer);
    if (isSlow) change(-1);
    isSlow = false;
  };
}

export const isServerSlow = () => slow > 0;

export function onServerWait(listener: () => void): () => void {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}
