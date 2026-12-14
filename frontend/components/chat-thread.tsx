"use client";

import { useEffect, useRef } from "react";
import { Citations } from "@/components/citations";
import { Mark } from "@/components/icons";
import { MarkdownMessage } from "@/components/markdown-message";
import { SAMPLE_FILENAME, SAMPLE_PROMPTS } from "@/lib/sample";
import type { ChatMessage, LibraryDocument } from "@/lib/types";

type ChatThreadProps = {
  messages: ChatMessage[];
  documents: LibraryDocument[];
  library: "pending" | "loading" | "ready";
  onPrompt: (prompt: string) => void;
  onSample: () => void;
  onBrowse: () => void;
  canIndex: boolean;
};

export function ChatThread({
  messages,
  documents,
  library,
  onPrompt,
  onSample,
  onBrowse,
  canIndex,
}: ChatThreadProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const hasSample = documents.some((document) => document.filename === SAMPLE_FILENAME);

  useEffect(() => {
    const node = scroller.current;
    if (!node) return;
    const distance = node.scrollHeight - node.scrollTop - node.clientHeight;
    if (distance < 180) bottom.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  return (
    <div id="conversation" ref={scroller} className="min-h-0 flex-1 overflow-y-auto scroll">
      <div className="mx-auto flex w-full max-w-[42rem] flex-col px-4 py-8 md:px-6">
        {messages.length === 0 ? (
          <EmptyState
            library={library}
            hasDocuments={documents.length > 0}
            hasSample={hasSample}
            onPrompt={onPrompt}
            onSample={onSample}
            onBrowse={onBrowse}
            canIndex={canIndex}
          />
        ) : (
          <ol className="flex flex-col gap-8" aria-live="polite">
            {messages.map((message) => (
              <li key={message.id} className="rise">
                {message.role === "user" ? (
                  <div className="ml-auto max-w-[min(100%,34rem)] rounded-2xl bg-ink px-4 py-2.5 text-[15px] leading-6 text-canvas">
                    <p className="whitespace-pre-wrap">{message.content}</p>
                  </div>
                ) : (
                  <div>
                    {message.pending && !message.content && !message.error ? (
                      <p className="text-[15px] text-muted">Searching your documents…</p>
                    ) : null}
                    {message.content ? <MarkdownMessage text={message.content} /> : null}
                    {message.pending && message.content ? (
                      <span className="ml-0.5 inline-block h-4 w-px translate-y-0.5 bg-accent caret" />
                    ) : null}
                    {message.error ? (
                      <p className="text-[15px] text-danger">{message.error}</p>
                    ) : null}
                    {message.citations ? <Citations citations={message.citations} /> : null}
                  </div>
                )}
              </li>
            ))}
          </ol>
        )}
        <div ref={bottom} />
      </div>
    </div>
  );
}

function EmptyState({
  library,
  hasDocuments,
  hasSample,
  onPrompt,
  onSample,
  onBrowse,
  canIndex,
}: {
  library: ChatThreadProps["library"];
  hasDocuments: boolean;
  hasSample: boolean;
  onPrompt: (prompt: string) => void;
  onSample: () => void;
  onBrowse: () => void;
  canIndex: boolean;
}) {
  if (library !== "ready") {
    return (
      <div className="space-y-3 pt-16" aria-hidden>
        <div className="h-4 w-2/3 rounded bg-wash" />
        <div className="h-4 w-1/2 rounded bg-wash" />
        <div className="h-4 w-3/5 rounded bg-wash" />
      </div>
    );
  }

  if (!hasDocuments) {
    return (
      <div className="mx-auto max-w-md pt-16 text-center md:pt-24">
        <div className="mx-auto mb-5 flex h-12 w-12 items-center justify-center rounded-2xl border border-line text-accent">
          <Mark className="h-6 w-6" />
        </div>
        <h2 className="text-xl font-medium tracking-tight">A quiet room for your documents.</h2>
        <p className="mt-2 text-sm leading-6 text-muted">
          Upload a PDF or note. Atrium answers only from what you add to this browser session, and
          cites the passage it used.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          <button
            type="button"
            onClick={onSample}
            disabled={!canIndex}
            className="h-9 rounded-full bg-accent px-4 text-sm font-medium text-accent-ink disabled:opacity-50"
          >
            Load the sample note
          </button>
          <button
            type="button"
            onClick={onBrowse}
            disabled={!canIndex}
            className="h-9 rounded-full border border-line px-4 text-sm text-ink hover:bg-wash disabled:opacity-50"
          >
            Upload a file
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="pt-10">
      <h2 className="text-lg font-medium tracking-tight">Ask about this session.</h2>
      <p className="mt-1 text-sm text-muted">
        Answers stay inside the files you uploaded. If a passage is not there, Atrium will say so.
      </p>
      {hasSample ? (
        <div className="mt-4 flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => onPrompt(prompt)}
              disabled={!canIndex}
              className="rounded-full border border-line px-3 py-1.5 text-left text-[13px] text-ink hover:bg-wash disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
