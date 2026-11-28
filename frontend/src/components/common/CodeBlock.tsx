"use client";

import React, { useState } from "react";
import { Check, Copy } from "lucide-react";

interface CodeBlockProps {
  code: string;
  language?: string;
  filename?: string;
  startLine?: number;
  highlightLines?: number[];
  showLineNumbers?: boolean;
}

export function CodeBlock({
  code,
  language = "javascript",
  filename,
  startLine = 1,
  highlightLines = [],
  showLineNumbers = true,
}: CodeBlockProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const lines = code.split("\n");

  return (
    <div className="rounded-xl border border-[#E8DECF] bg-white overflow-hidden text-xs shadow-sm">
      {filename && (
        <div className="flex items-center justify-between px-4 py-2 bg-[#F5EFE4] border-b border-[#E8DECF]">
          <span className="font-mono text-xs text-[#111111] font-medium truncate">
            {filename}
          </span>
          <div className="flex items-center space-x-2">
            <span className="text-[10px] uppercase font-mono tracking-wider text-[#6B665F]">
              {language}
            </span>
            <button
              onClick={handleCopy}
              className="p-1 rounded hover:bg-[#E8DECF] text-[#6B665F] transition-colors"
              title="Copy code"
            >
              {copied ? (
                <Check className="w-3.5 h-3.5 text-[#111111]" />
              ) : (
                <Copy className="w-3.5 h-3.5" />
              )}
            </button>
          </div>
        </div>
      )}

      <div className="overflow-x-auto p-3 font-mono text-[11px] leading-relaxed text-[#111111] bg-white">
        <table className="w-full border-collapse">
          <tbody>
            {lines.map((line, idx) => {
              const lineNumber = startLine + idx;
              const isHighlighted = highlightLines.includes(lineNumber);

              return (
                <tr
                  key={idx}
                  className={isHighlighted ? "bg-[#F5EFE4]" : "hover:bg-[#FAF6EE]"}
                >
                  {showLineNumbers && (
                    <td className="w-10 pr-3 text-right select-none text-[#6B665F] border-r border-[#E8DECF] opacity-60">
                      {lineNumber}
                    </td>
                  )}
                  <td className="pl-3 whitespace-pre font-mono">{line}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
