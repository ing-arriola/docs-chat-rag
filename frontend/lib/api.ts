import { beginRequest } from "@/lib/activity";
import { markOffline, markOnline } from "@/lib/reachability";
import { getSessionId } from "@/lib/session";
import type { ChatMessage, Citation, Health, LibraryDocument } from "@/lib/types";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function apiBase(): string {
  return (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
}

async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail[0] && typeof body.detail[0] === "object") {
      const first = body.detail[0] as { msg?: string };
      if (first.msg) return first.msg;
    }
  } catch {
    /* non-JSON body */
  }
  return `Request failed (${response.status}).`;
}

function sessionHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  headers.set("X-Session-Id", getSessionId());
  return headers;
}

type DocumentJson = {
  id: string;
  filename: string;
  size_bytes: number;
  chunk_count: number;
  created_at: string;
};

type SourceJson = {
  document_id: string;
  filename: string;
  page: number | null;
  chunk_index: number;
  snippet: string;
  score: number;
};

function mapDocument(row: DocumentJson): LibraryDocument {
  return {
    id: row.id,
    filename: row.filename,
    sizeBytes: row.size_bytes,
    chunkCount: row.chunk_count,
    createdAt: row.created_at,
  };
}

function mapCitation(row: SourceJson): Citation {
  return {
    documentId: row.document_id,
    filename: row.filename,
    page: row.page,
    chunkIndex: row.chunk_index,
    snippet: row.snippet,
    score: row.score,
  };
}

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  // Not tracked as a pending request. A slow probe must not raise the waiting
  // banner, and a failed probe must not mark the app offline — chat and
  // uploads are the proof that the API is up.
  const response = await fetch(`${apiBase()}/health`, { signal, cache: "no-store" });
  if (!response.ok) {
    if (response.status < 500) markOnline();
    throw new ApiError(response.status, "Health check failed");
  }
  const health = (await response.json()) as Health;
  markOnline();
  return health;
}

const RETRY_BUDGET_MS = 60_000;

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

// A waking server shows up as a 503 or as a dropped connection (TypeError from
// fetch). Keep trying for up to a minute instead of giving up after a second,
// but never retry a deliberate abort or a real 4xx answer.
function isTransient(error: unknown): boolean {
  if (isAbort(error)) return false;
  if (error instanceof ApiError) return error.status === 503 || error.status === 502 || error.status === 504;
  return error instanceof TypeError;
}

function noteTerminal(error: unknown, startedAt: number, attempt: number): void {
  if (isAbort(error)) return;
  const gateway = error instanceof ApiError && (error.status === 502 || error.status === 503 || error.status === 504);
  // The retry loop already ran. One dropped attempt is not an outage; giving
  // up after another try is. Any other HTTP status means the server answered.
  if ((error instanceof TypeError || gateway) && attempt > 0) {
    markOffline(startedAt);
    return;
  }
  if (error instanceof ApiError) markOnline();
}

async function withTransientRetry<T>(run: () => Promise<T>, options: { track?: boolean } = {}): Promise<T> {
  const done = options.track === false ? () => {} : beginRequest();
  const startedAt = Date.now();
  try {
    for (let attempt = 0; ; attempt += 1) {
      try {
        const value = await run();
        markOnline();
        return value;
      } catch (error) {
        const wait = Math.min(500 * (attempt + 1), 4000);
        if (!isTransient(error) || Date.now() - startedAt + wait > RETRY_BUDGET_MS) {
          noteTerminal(error, startedAt, attempt);
          throw error;
        }
        await new Promise((resolve) => setTimeout(resolve, wait));
      }
    }
  } finally {
    done();
  }
}

export async function listDocuments(): Promise<LibraryDocument[]> {
  return withTransientRetry(async () => {
    const response = await fetch(`${apiBase()}/documents`, {
      headers: sessionHeaders(),
      cache: "no-store",
    });
    if (!response.ok) throw new ApiError(response.status, await readError(response));
    const rows = (await response.json()) as DocumentJson[];
    return rows.map(mapDocument);
  });
}

export async function uploadDocument(file: File): Promise<LibraryDocument> {
  return withTransientRetry(async () => {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch(`${apiBase()}/documents`, {
      method: "POST",
      headers: sessionHeaders(),
      body,
    });
    if (!response.ok) throw new ApiError(response.status, await readError(response));
    return mapDocument((await response.json()) as DocumentJson);
  }, { track: false });
}

export async function loadSample(): Promise<LibraryDocument> {
  return withTransientRetry(async () => {
    const response = await fetch(`${apiBase()}/documents/sample`, {
      method: "POST",
      headers: sessionHeaders(),
    });
    if (!response.ok) throw new ApiError(response.status, await readError(response));
    return mapDocument((await response.json()) as DocumentJson);
  });
}

export async function deleteDocument(id: string): Promise<void> {
  return withTransientRetry(async () => {
    const response = await fetch(`${apiBase()}/documents/${id}`, {
      method: "DELETE",
      headers: sessionHeaders(),
    });
    if (response.status === 204) return;
    throw new ApiError(response.status, await readError(response));
  });
}

export type ChatEvent =
  | { type: "sources"; sources: Citation[] }
  | { type: "token"; text: string }
  | { type: "done" }
  | { type: "error"; message: string };

function parseSse(block: string): ChatEvent | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data.push(line.slice(5).trim());
  }
  if (!data.length) return null;
  const payload = JSON.parse(data.join("\n")) as {
    sources?: SourceJson[];
    text?: string;
    message?: string;
  };
  if (event === "sources") return { type: "sources", sources: (payload.sources ?? []).map(mapCitation) };
  if (event === "token") return { type: "token", text: payload.text ?? "" };
  if (event === "error") return { type: "error", message: payload.message ?? "The model request failed." };
  if (event === "done") return { type: "done" };
  return null;
}

export async function streamChat(
  message: string,
  history: Pick<ChatMessage, "role" | "content">[],
  onEvent: (event: ChatEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await withTransientRetry(async () => {
    const res = await fetch(`${apiBase()}/chat`, {
      method: "POST",
      headers: sessionHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        message,
        history: history.slice(-8).map((turn) => ({
          role: turn.role,
          content: turn.content.slice(0, 4000),
        })),
      }),
      signal,
      cache: "no-store",
    });
    if (!res.ok || !res.body) {
      throw new ApiError(res.status, await readError(res));
    }
    return res;
  });
  const body = response.body;
  if (!body) {
    throw new ApiError(response.status, "Empty response.");
  }
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      const parsed = parseSse(part);
      if (parsed) onEvent(parsed);
    }
  }
}
