"use client";

import { useEffect, useRef } from "react";

type ComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  onStop: () => void;
  streaming: boolean;
  blocked: boolean;
  placeholder: string;
};

export function Composer({
  value,
  onChange,
  onSend,
  onStop,
  streaming,
  blocked,
  placeholder,
}: ComposerProps) {
  const field = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const node = field.current;
    if (!node) return;
    node.style.height = "0px";
    node.style.height = `${Math.min(node.scrollHeight, 160)}px`;
  }, [value]);

  const canSend = !blocked && !streaming && value.trim().length > 0;

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (canSend) onSend();
      }}
      className="rounded-2xl border border-line bg-elev shadow-[var(--shadow)]"
    >
      <label htmlFor="message" className="sr-only">
        Message
      </label>
      <textarea
        id="message"
        ref={field}
        rows={1}
        value={value}
        maxLength={4000}
        disabled={blocked || streaming}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            if (canSend) onSend();
          }
        }}
        className="max-h-40 w-full resize-none bg-transparent px-4 pt-3.5 text-[15px] leading-6 text-ink outline-none placeholder:text-faint disabled:cursor-not-allowed disabled:opacity-60"
      />
      <div className="flex items-center justify-between gap-3 px-3 pb-3">
        <p className="hidden text-[12px] text-faint sm:block">
          {value.length > 3200 ? `${value.length}/4000 · ` : null}
          Enter to send, Shift+Enter for a new line
        </p>
        {streaming ? (
          <button
            type="button"
            onClick={onStop}
            className="ml-auto h-8 rounded-full border border-line px-3 text-sm text-ink hover:bg-wash"
          >
            Stop
          </button>
        ) : (
          <button
            type="submit"
            disabled={!canSend}
            className="ml-auto h-8 rounded-full bg-accent px-3.5 text-sm font-medium text-accent-ink disabled:opacity-40"
          >
            Send
          </button>
        )}
      </div>
    </form>
  );
}
