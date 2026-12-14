export type LibraryDocument = {
  id: string;
  filename: string;
  sizeBytes: number;
  chunkCount: number;
  createdAt: string;
};

export type Citation = {
  documentId: string;
  filename: string;
  page: number | null;
  chunkIndex: number;
  snippet: string;
  score: number;
};

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  pending?: boolean;
  error?: string;
};

export type Health = {
  status: "ok" | "degraded";
  database: "ok" | "error" | "skipped";
  model: "ready" | "loading" | "error" | "skipped";
  embedding_model: string;
  llm: string;
  max_upload_mb: number;
  session_ttl_hours: number;
};

export type LinkState =
  | { kind: "connecting" }
  | { kind: "waking" }
  | { kind: "database" }
  | { kind: "model-error" }
  | { kind: "ready"; model: Health["model"] };
