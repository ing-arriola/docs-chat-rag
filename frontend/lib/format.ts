import type { Citation } from "@/lib/types";

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatRelative(iso: string): string {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "";
  const minutes = Math.round((Date.now() - then) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

export function fileKind(filename: string): string {
  const extension = filename.split(".").pop()?.toLowerCase() ?? "";
  if (extension === "pdf") return "PDF";
  if (extension === "md" || extension === "markdown") return "MD";
  if (extension === "txt") return "TXT";
  return (extension || "file").slice(0, 4).toUpperCase();
}

export function citationLabel(citation: Citation): string {
  if (citation.page != null) return `${citation.filename}, p. ${citation.page}`;
  return `${citation.filename}, chunk ${citation.chunkIndex + 1}`;
}

export function apiHost(): string {
  const raw = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  try {
    return new URL(raw).host;
  } catch {
    return raw;
  }
}
