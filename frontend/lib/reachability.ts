"use client";

import { useSyncExternalStore } from "react";

// The header dot reads this. Any real API response moves it to online.
// Only a user-facing call that exhausted its retries (a down or unreachable
// server, not a slow health probe) moves it to offline.

export type Reach = "unknown" | "online" | "offline";

const SERVER_REACH: Reach = "unknown";

let reach: Reach = "unknown";
let onlineAt = 0;
const listeners = new Set<() => void>();

function emit(): void {
  for (const listener of listeners) listener();
}

export function markOnline(): void {
  onlineAt = Date.now();
  if (reach === "online") return;
  reach = "online";
  emit();
}

// `startedAt` is when the failing call began. A success from any other call
// that landed after that is newer evidence, so this failure must not demote it.
export function markOffline(startedAt: number): void {
  if (onlineAt >= startedAt) return;
  if (reach === "offline") return;
  reach = "offline";
  emit();
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useReachability(): Reach {
  return useSyncExternalStore(subscribe, () => reach, () => SERVER_REACH);
}
