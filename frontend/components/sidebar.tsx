"use client";

import { useEffect, useId, useRef, useState, type RefObject } from "react";
import { CloseIcon, Mark } from "@/components/icons";
import { cn } from "@/lib/cn";
import { fileKind, formatBytes, formatRelative } from "@/lib/format";
import type { LibraryDocument } from "@/lib/types";

type SidebarProps = {
  documents: LibraryDocument[];
  library: "pending" | "loading" | "ready";
  uploading: boolean;
  error: string | null;
  ttlHours: number;
  open: boolean;
  onClose: () => void;
  onUpload: (files: File[]) => void;
  onSample: () => void;
  onDelete: (id: string) => void;
  onNewSession: () => void;
  inputRef: RefObject<HTMLInputElement | null>;
  canIndex: boolean;
};

export function Sidebar({
  documents,
  library,
  uploading,
  error,
  ttlHours,
  open,
  onClose,
  onUpload,
  onSample,
  onDelete,
  onNewSession,
  inputRef,
  canIndex,
}: SidebarProps) {
  const inputId = useId();
  const closeRef = useRef<HTMLButtonElement>(null);
  const [dragOver, setDragOver] = useState(false);
  const [armed, setArmed] = useState<string | null>(null);

  useEffect(() => {
    if (!armed) return;
    const timer = window.setTimeout(() => setArmed(null), 2500);
    return () => window.clearTimeout(timer);
  }, [armed]);

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  function takeFiles(list: FileList | null) {
    if (uploading || !canIndex) return;
    const files = Array.from(list ?? []);
    if (!files.length) return;
    onUpload(files);
  }

  return (
    <>
      {open ? (
        <button
          type="button"
          aria-label="Close library"
          className="fixed inset-0 z-20 bg-black/50 md:hidden"
          onClick={onClose}
        />
      ) : null}
      <aside
        className={cn(
          "z-30 flex w-[min(100%,272px)] shrink-0 flex-col border-line bg-elev",
          "fixed inset-y-0 left-0 border-r md:static",
          open ? "flex" : "hidden md:flex",
        )}
        aria-label="Document library"
      >
        <div className="flex items-center justify-between px-4 pb-2 pt-5">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-line text-accent">
              <Mark />
            </span>
            <div>
              <p className="text-[15px] font-medium tracking-tight">Atrium</p>
              <p className="text-[12px] text-faint">This browser only</p>
            </div>
          </div>
          <button
            ref={closeRef}
            type="button"
            className="flex h-8 w-8 items-center justify-center rounded-full text-muted hover:bg-wash md:hidden"
            aria-label="Close library"
            onClick={onClose}
          >
            <CloseIcon />
          </button>
        </div>

        <div className="flex flex-col gap-2 px-3 pt-3">
          <label
            htmlFor={inputId}
            onDragOver={(event) => {
              event.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onClick={(event) => {
              if (uploading || !canIndex) event.preventDefault();
            }}
            onDrop={(event) => {
              event.preventDefault();
              setDragOver(false);
              takeFiles(event.dataTransfer.files);
            }}
            className={cn(
              "cursor-pointer rounded-xl border border-dashed px-3 py-3 text-[13px] leading-5 text-muted",
              dragOver ? "border-accent bg-wash text-ink" : "border-line",
            )}
          >
            <span className="block text-ink">Drop a PDF, txt, or markdown file</span>
            <span className="text-faint">or click to browse</span>
            <input
              id={inputId}
              ref={inputRef}
              type="file"
              accept=".pdf,.txt,.md,.markdown,application/pdf,text/plain,text/markdown"
              multiple
              className="sr-only"
              onChange={(event) => {
                takeFiles(event.target.files);
                event.target.value = "";
              }}
            />
          </label>
          <button
            type="button"
            onClick={onSample}
            disabled={uploading || !canIndex}
            className="h-9 rounded-full bg-accent text-sm font-medium text-accent-ink hover:opacity-90 disabled:opacity-50"
          >
            {uploading ? "Indexing…" : "Load the sample note"}
          </button>
          {error ? <p className="px-1 text-[13px] leading-5 text-danger">{error}</p> : null}
        </div>

        <div className="mt-4 min-h-0 flex-1 overflow-y-auto px-2 scroll">
          <p className="px-2 pb-1 text-[11px] font-medium uppercase tracking-[0.14em] text-faint">
            Documents
          </p>
          {library !== "ready" ? (
            <div className="space-y-2 px-2 py-2" aria-hidden>
              <div className="h-10 rounded-lg bg-wash" />
              <div className="h-10 rounded-lg bg-wash" />
            </div>
          ) : documents.length === 0 ? (
            <p className="px-2 py-3 text-[13px] leading-5 text-muted">
              Nothing indexed in this session yet.
            </p>
          ) : (
            <ul className="flex flex-col">
              {documents.map((document) => (
                <li key={document.id} className="group flex items-start gap-2 rounded-lg px-2 py-2 hover:bg-wash">
                  <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-sunken font-mono text-[10px] text-muted">
                    {fileKind(document.filename)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] text-ink">{document.filename}</span>
                    <span className="block text-[12px] text-faint">
                      {document.chunkCount} {document.chunkCount === 1 ? "chunk" : "chunks"}
                      {" · "}
                      {formatBytes(document.sizeBytes)}
                      {" · "}
                      {formatRelative(document.createdAt)}
                    </span>
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      if (armed === document.id) onDelete(document.id);
                      else setArmed(document.id);
                    }}
                    className="mt-1 shrink-0 rounded-md px-1.5 py-1 text-[11px] text-faint hover:text-danger"
                  >
                    {armed === document.id ? "Confirm" : "Remove"}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="border-t border-line px-4 py-3">
          <button
            type="button"
            onClick={onNewSession}
            className="text-[13px] text-muted underline decoration-line underline-offset-2 hover:text-ink"
          >
            New session
          </button>
          <p className="mt-1.5 text-[12px] leading-5 text-faint">
            Files in an idle session are deleted after {ttlHours} hours. Do not upload secrets.
          </p>
        </div>
      </aside>
    </>
  );
}
