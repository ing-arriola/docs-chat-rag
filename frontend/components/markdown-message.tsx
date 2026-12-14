import type { Components } from "react-markdown";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const components: Components = {
  p: ({ children }) => <p className="mb-3 last:mb-0">{children}</p>,
  ul: ({ children }) => <ul className="mb-3 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>,
  ol: ({ children }) => <ol className="mb-3 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>,
  li: ({ children }) => <li>{children}</li>,
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="underline decoration-line underline-offset-2"
    >
      {children}
    </a>
  ),
  h1: ({ children }) => <h3 className="mb-2 mt-4 font-medium first:mt-0">{children}</h3>,
  h2: ({ children }) => <h3 className="mb-2 mt-4 font-medium first:mt-0">{children}</h3>,
  h3: ({ children }) => <h3 className="mb-2 mt-4 font-medium first:mt-0">{children}</h3>,
  pre: ({ children }) => <pre className="mb-3 overflow-x-auto last:mb-0">{children}</pre>,
  code: ({ className, children }) =>
    className ? (
      <code className="block rounded-lg bg-sunken px-3 py-2 font-mono text-[13px] leading-5">
        {children}
      </code>
    ) : (
      <code className="rounded bg-sunken px-1 py-0.5 font-mono text-[0.92em]">{children}</code>
    ),
};

export function MarkdownMessage({ text }: { text: string }) {
  return (
    <div className="text-[15px] leading-7 text-ink">
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
        {text}
      </ReactMarkdown>
    </div>
  );
}
