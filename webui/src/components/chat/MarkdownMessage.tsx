import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import rehypeHighlight from "rehype-highlight";
import "highlight.js/styles/github.css";

export default function MarkdownMessage({ content }: { content: string }) {
  return (
    <div
      className="prose prose-sm max-w-none
        prose-headings:font-semibold prose-headings:text-ink
        prose-p:my-2 prose-p:leading-relaxed prose-p:text-ink
        prose-strong:text-slate-900
        prose-li:my-0.5 prose-ul:my-2 prose-ol:my-2
        prose-code:text-pink-600 prose-code:bg-surface-2 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:text-[0.85em] prose-code:before:content-[''] prose-code:after:content-['']
        prose-pre:bg-slate-900 prose-pre:text-slate-100 prose-pre:rounded-lg prose-pre:text-xs
        prose-table:text-xs prose-table:my-3
        prose-th:bg-surface-2 prose-th:px-3 prose-th:py-2 prose-th:text-left prose-th:font-semibold prose-th:border prose-th:border-line
        prose-td:px-3 prose-td:py-1.5 prose-td:border prose-td:border-line
        prose-a:text-primary"
    >
      <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>
        {content}
      </ReactMarkdown>
    </div>
  );
}
