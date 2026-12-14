"use client";

import { useState } from "react";
import { citationLabel } from "@/lib/format";
import type { Citation } from "@/lib/types";

export function Citations({ citations }: { citations: Citation[] }) {
  const [open, setOpen] = useState<number | null>(null);
  if (!citations.length) return null;

  return (
    <ul className="mt-3 flex flex-col gap-1.5">
      {citations.map((citation, index) => {
        const expanded = open === index;
        const label = citationLabel(citation);
        return (
          <li key={`${citation.documentId}-${citation.chunkIndex}-${index}`}>
            <button
              type="button"
              aria-expanded={expanded}
              onClick={() => setOpen(expanded ? null : index)}
              className="flex w-full items-center justify-between gap-3 rounded-lg border border-line bg-elev px-3 py-2 text-left hover:bg-wash"
            >
              <span className="truncate text-[13px] text-ink">{label}</span>
              <span className="shrink-0 font-mono text-[11px] text-faint">
                {citation.score.toFixed(2)}
              </span>
            </button>
            {expanded ? (
              <p className="px-3 py-2 text-[13px] leading-5 text-muted">{citation.snippet}</p>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
