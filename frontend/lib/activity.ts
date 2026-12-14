"use client";

import { useEffect, useState } from "react";

// Tracks API calls that are genuinely waiting for the server. The "waiting"
// banner reads from here, so it only shows while something is actually pending
// and slow, and it clears the moment the server answers.

let pending = 0;
const listeners = new Set<() => void>();

function emit() {
  for (const listener of listeners) listener();
}

export function beginRequest(): () => void {
  pending += 1;
  emit();
  let finished = false;
  return () => {
    if (finished) return;
    finished = true;
    pending = Math.max(0, pending - 1);
    emit();
  };
}

/** True once at least one tracked request has been pending for `thresholdMs`. */
export function useSlowPending(thresholdMs = 4000): boolean {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    let timer = 0;
    const sync = () => {
      if (pending === 0) {
        window.clearTimeout(timer);
        timer = 0;
        setSlow(false);
        return;
      }
      if (!timer) {
        timer = window.setTimeout(() => {
          timer = 0;
          if (pending > 0) setSlow(true);
        }, thresholdMs);
      }
    };
    listeners.add(sync);
    sync();
    return () => {
      listeners.delete(sync);
      window.clearTimeout(timer);
    };
  }, [thresholdMs]);

  return slow;
}
