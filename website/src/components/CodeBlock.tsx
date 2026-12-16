interface CodeBlockProps {
  title?: string;
  language?: string;
  code: string;
}

export function CodeBlock({ title, language, code }: CodeBlockProps) {
  return (
    <div className="overflow-hidden rounded-lg border border-white/[0.09] bg-[#070A10]">
      {(title || language) && (
        <div className="flex items-center justify-between border-b border-white/[0.06] bg-[#0B1424]/70 px-4 py-2">
          <span className="font-[family-name:var(--font-mono)] text-xs text-[#9EB0C7]">
            {title ?? "snippet"}
          </span>
          {language && (
            <span className="font-[family-name:var(--font-mono)] text-[10px] uppercase tracking-wider text-[#42BFFF]">
              {language}
            </span>
          )}
        </div>
      )}
      <pre className="overflow-x-auto p-4 font-[family-name:var(--font-mono)] text-xs leading-relaxed text-[#E5EDF7]">
        <code>{code}</code>
      </pre>
    </div>
  );
}
