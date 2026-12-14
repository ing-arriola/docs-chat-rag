import type { ChatMessage } from "@/lib/types";

const SESSION_KEY = "atrium-session-id";
const UUID_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function getSessionId(): string {
  const existing = localStorage.getItem(SESSION_KEY);
  if (existing && UUID_RE.test(existing)) return existing.toLowerCase();
  const id = crypto.randomUUID();
  localStorage.setItem(SESSION_KEY, id);
  return id;
}

export function replaceSessionId(): string {
  const id = crypto.randomUUID();
  localStorage.setItem(SESSION_KEY, id);
  return id;
}

export function chatStorageKey(sessionId: string): string {
  return `atrium-chat:${sessionId}`;
}

const EMPTY_MESSAGES: ChatMessage[] = [];
let cacheKey = "";
let cacheValue: ChatMessage[] = EMPTY_MESSAGES;

export function emptyMessages(): ChatMessage[] {
  return EMPTY_MESSAGES;
}

export function readStoredMessages(): ChatMessage[] {
  const id = getSessionId();
  const raw = sessionStorage.getItem(chatStorageKey(id)) ?? "";
  const key = `${id}\n${raw}`;
  if (key === cacheKey) return cacheValue;
  cacheKey = key;
  if (!raw) {
    cacheValue = EMPTY_MESSAGES;
    return cacheValue;
  }
  try {
    const parsed = JSON.parse(raw) as ChatMessage[];
    cacheValue = Array.isArray(parsed)
      ? parsed.filter((message) => message && !message.pending).slice(-40)
      : EMPTY_MESSAGES;
  } catch {
    cacheValue = EMPTY_MESSAGES;
  }
  return cacheValue;
}

export function writeStoredMessages(messages: ChatMessage[]): void {
  const stable = messages.filter((message) => !message.pending).slice(-40);
  const id = getSessionId();
  const raw = JSON.stringify(stable);
  sessionStorage.setItem(chatStorageKey(id), raw);
  cacheKey = `${id}\n${raw}`;
  cacheValue = stable;
}
