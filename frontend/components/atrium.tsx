"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import { ChatThread } from "@/components/chat-thread";
import { Composer } from "@/components/composer";
import { MenuIcon } from "@/components/icons";
import { Sidebar } from "@/components/sidebar";
import { ThemeToggle } from "@/components/theme-toggle";
import { useSlowPending } from "@/lib/activity";
import { ApiError, deleteDocument, getHealth, listDocuments, loadSample, streamChat, uploadDocument } from "@/lib/api";
import { cn } from "@/lib/cn";
import { apiHost } from "@/lib/format";
import { isAcceptedFile } from "@/lib/sample";
import {
  chatStorageKey,
  emptyMessages,
  getSessionId,
  readStoredMessages,
  replaceSessionId,
  writeStoredMessages,
} from "@/lib/session";
import type { ChatMessage, LinkState, LibraryDocument } from "@/lib/types";

export function Atrium() {
  const [documents, setDocuments] = useState<LibraryDocument[]>([]);
  const [library, setLibrary] = useState<"pending" | "loading" | "ready">("pending");
  const storedMessages = useSyncExternalStore(subscribeNoop, readStoredMessages, emptyMessages);
  const [liveMessages, setLiveMessages] = useState<ChatMessage[] | null>(null);
  const messages = liveMessages ?? storedMessages;
  const [draft, setDraft] = useState("");
  const [link, setLink] = useState<LinkState>({ kind: "connecting" });
  const [docsError, setDocsError] = useState<string | null>(null);
  const [chatError, setChatError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [reloadToken, setReloadToken] = useState(0);
  const [maxUploadMb, setMaxUploadMb] = useState(8);
  const [ttlHours, setTtlHours] = useState(24);
  const fileRef = useRef<HTMLInputElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  const slow = useSlowPending(4000);

  useEffect(() => {
    if (liveMessages === null) return;
    writeStoredMessages(liveMessages);
  }, [liveMessages]);

  useEffect(() => {
    let cancelled = false;
    let timer = 0;
    let failures = 0;

    const schedule = (delay: number) => {
      timer = window.setTimeout(() => void ping(), delay);
    };

    const ping = async () => {
      const controller = new AbortController();
      // The probe only feeds the status dot. It must never give up early on a
      // slow-but-working server, so the timeout is generous.
      const timeout = window.setTimeout(() => controller.abort(), 30000);
      try {
        const health = await getHealth(controller.signal);
        if (cancelled) return;
        failures = 0;
        setMaxUploadMb(health.max_upload_mb);
        setTtlHours(health.session_ttl_hours);
        if (health.database === "error") {
          setLink({ kind: "database" });
          schedule(3000);
          return;
        }
        if (health.model === "error") {
          setLink({ kind: "model-error" });
          schedule(5000);
          return;
        }
        setLink({ kind: "ready", model: health.model });
        schedule(health.model === "loading" ? 3000 : 30000);
      } catch {
        if (cancelled) return;
        failures += 1;
        setLink(failures >= 2 ? { kind: "waking" } : { kind: "connecting" });
        schedule(3000);
      } finally {
        window.clearTimeout(timeout);
      }
    };

    void ping();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, []);

  const online = link.kind === "ready";

  useEffect(() => {
    // Load the library right away. Waiting for the health probe first is what
    // used to leave the app unusable whenever the probe was slow.
    let cancelled = false;
    listDocuments()
      .then((rows) => {
        if (cancelled) return;
        setDocuments(rows);
        setLibrary("ready");
        setDocsError(null);
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setDocsError(error instanceof ApiError ? error.message : "Could not load documents.");
        setLibrary("ready");
      });
    return () => {
      cancelled = true;
    };
  }, [online, reloadToken]);

  async function handleUpload(files: File[]) {
    setDocsError(null);
    setUploading(true);
    try {
      for (const file of files) {
        if (!isAcceptedFile(file.name)) {
          throw new ApiError(400, "Upload a PDF, .txt, or .md file.");
        }
        if (file.size > maxUploadMb * 1024 * 1024) {
          throw new ApiError(413, `Files must be ${maxUploadMb} MB or smaller.`);
        }
        const document = await uploadDocument(file);
        setDocuments((current) => [document, ...current.filter((item) => item.id !== document.id)]);
        setLibrary("ready");
      }
    } catch (error) {
      setDocsError(error instanceof ApiError ? error.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleSample() {
    setDocsError(null);
    setUploading(true);
    try {
      const document = await loadSample();
      setDocuments((current) => [document, ...current.filter((item) => item.id !== document.id)]);
      setLibrary("ready");
    } catch (error) {
      setDocsError(error instanceof ApiError ? error.message : "Could not load the sample.");
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(id: string) {
    setDocsError(null);
    try {
      await deleteDocument(id);
      const remaining = documents.filter((document) => document.id !== id);
      setDocuments(remaining);
      if (remaining.length === 0) {
        setLiveMessages([]);
        setChatError(null);
      }
    } catch (error) {
      setDocsError(error instanceof ApiError ? error.message : "Could not delete that document.");
    }
  }

  function handleNewSession() {
    abortRef.current?.abort();
    const previous = getSessionId();
    sessionStorage.removeItem(chatStorageKey(previous));
    replaceSessionId();
    setLiveMessages([]);
    setDocuments([]);
    setDocsError(null);
    setChatError(null);
    setDraft("");
    setLibrary("pending");
    setReloadToken((value) => value + 1);
  }

  async function send(text: string) {
    const question = text.trim();
    if (!question || streaming) return;
    if (!documents.length) {
      setChatError("Upload a document first, or load the sample note.");
      return;
    }
    const history = messages
      .filter((message) => !message.pending && message.content.trim())
      .slice(-8)
      .map((message) => ({ role: message.role, content: message.content }));
    const userId = crypto.randomUUID();
    const assistantId = crypto.randomUUID();
    setChatError(null);
    setDraft("");
    setStreaming(true);
    setLiveMessages((current) => [
      ...(current ?? messages),
      { id: userId, role: "user", content: question },
      { id: assistantId, role: "assistant", content: "", pending: true, citations: [] },
    ]);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      await streamChat(question, history, (event) => {
      setLiveMessages((current) =>
        (current ?? messages).map((message) => {
            if (message.id !== assistantId) return message;
            if (event.type === "sources") return { ...message, citations: event.sources };
            if (event.type === "token") {
              return { ...message, content: message.content + event.text, pending: true };
            }
            if (event.type === "error") {
              return { ...message, pending: false, error: event.message };
            }
            return { ...message, pending: false };
          }),
        );
      }, controller.signal);
      setLiveMessages((current) =>
        (current ?? messages).map((message) =>
          message.id === assistantId ? { ...message, pending: false } : message,
        ),
      );
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        setLiveMessages((current) =>
          (current ?? messages).map((message) =>
            message.id === assistantId ? { ...message, pending: false } : message,
          ),
        );
      } else {
        const detail = error instanceof ApiError ? error.message : "The request failed.";
        setLiveMessages((current) =>
          (current ?? messages).map((message) =>
            message.id === assistantId ? { ...message, pending: false, error: detail } : message,
          ),
        );
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  }

  const modelLoading = link.kind === "ready" && link.model === "loading";
  // Nothing here waits on the health probe. The server answers (or retries)
  // each request itself, so a slow probe can never lock the controls.
  const canIndex = true;
  const blocked = uploading || documents.length === 0;
  const status = statusCopy(link);

  let placeholder = "Ask about your documents";
  if (!documents.length) placeholder = "Add a document to ask a question";
  else if (modelLoading) placeholder = "Ask about your documents (the model is still warming up)";

  return (
    <div className="flex h-dvh overflow-hidden bg-canvas text-ink">
      <a
        href="#conversation"
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-full focus:bg-elev focus:px-3 focus:py-2"
      >
        Skip to conversation
      </a>
      <Sidebar
        documents={documents}
        library={library}
        uploading={uploading}
        error={docsError}
        ttlHours={ttlHours}
        open={drawerOpen}
        onClose={closeDrawer}
        onUpload={handleUpload}
        onSample={() => void handleSample()}
        onDelete={(id) => void handleDelete(id)}
        onNewSession={handleNewSession}
        inputRef={fileRef}
        canIndex={canIndex}
      />
      <section className="relative flex min-w-0 flex-1 flex-col">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-56 bg-[radial-gradient(ellipse_at_top,var(--glow),transparent_68%)]" />
        {slow ? (
          <Notice
            title="Waiting for the server."
            body="This demo runs on a free web service that can sleep when idle, so a request can take up to a minute. You can keep using the page. This message goes away as soon as the server answers."
          />
        ) : link.kind === "waking" ? (
          <Notice
            title="Could not reach the server yet."
            body="Atrium keeps retrying in the background. If this stays, check your connection or reload the page."
          />
        ) : null}
        {link.kind === "database" ? (
          <Notice
            title="The API is up, but Postgres is not ready."
            body="The free Neon database also sleeps. Atrium retries on its own. This usually clears within a minute."
          />
        ) : null}
        {link.kind === "model-error" ? (
          <Notice
            title="The embedding model did not load."
            body="The service is awake, but local embeddings are unavailable. Check the service logs and rebuild if the model cache is missing."
          />
        ) : null}
        <header className="relative flex h-14 shrink-0 items-center justify-between border-b border-line px-3 md:px-5">
          <div className="flex items-center gap-2">
            <button
              type="button"
              className="flex h-8 w-8 items-center justify-center rounded-full text-muted hover:bg-wash md:hidden"
              aria-label="Open library"
              onClick={() => setDrawerOpen(true)}
            >
              <MenuIcon />
            </button>
            <p className="text-sm text-muted">Conversation</p>
          </div>
          <div className="flex items-center gap-2">
            <p className="flex items-center gap-2 text-[13px] text-muted" title={apiHost()}>
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  status.tone === "ok" && "bg-ok",
                  status.tone === "warn" && "bg-warn",
                  status.tone === "danger" && "bg-danger",
                  status.tone === "muted" && "bg-faint",
                  status.tone !== "ok" && "pulse-dot",
                )}
              />
              {status.label}
            </p>
            <ThemeToggle />
          </div>
        </header>
        <ChatThread
          messages={messages}
          documents={documents}
          onPrompt={(prompt) => void send(prompt)}
          onSample={() => void handleSample()}
          onBrowse={() => fileRef.current?.click()}
          canIndex={canIndex}
        />
        <div className="relative shrink-0 px-4 pb-4 md:px-6">
          <div className="mx-auto w-full max-w-[42rem]">
            {chatError ? <p className="mb-2 text-[13px] text-danger">{chatError}</p> : null}
            <Composer
              value={draft}
              onChange={setDraft}
              onSend={() => void send(draft)}
              onStop={() => abortRef.current?.abort()}
              streaming={streaming}
              blocked={blocked}
              placeholder={placeholder}
            />
          </div>
        </div>
      </section>
    </div>
  );
}

function subscribeNoop() {
  return () => {};
}

function Notice({ title, body }: { title: string; body: string }) {
  return (
    <div className="relative border-b border-line bg-elev px-4 py-3 md:px-5">
      <p className="text-sm text-ink">{title}</p>
      <p className="mt-0.5 max-w-2xl text-[13px] leading-5 text-muted">{body}</p>
      <div className="mt-2 h-px overflow-hidden bg-line">
        <div className="h-full w-1/3 bg-accent shimmer" />
      </div>
    </div>
  );
}

function statusCopy(link: LinkState): { label: string; tone: "ok" | "warn" | "muted" | "danger" } {
  switch (link.kind) {
    case "connecting":
      return { label: "Connecting", tone: "muted" };
    case "waking":
      return { label: "Reconnecting", tone: "warn" };
    case "database":
      return { label: "Database waking", tone: "warn" };
    case "model-error":
      return { label: "Model unavailable", tone: "danger" };
    case "ready":
      return link.model === "loading"
        ? { label: "Preparing model", tone: "warn" }
        : { label: "Ready", tone: "ok" };
  }
}
