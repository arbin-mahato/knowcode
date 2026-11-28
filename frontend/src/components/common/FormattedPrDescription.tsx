"use client";

import React, { useState } from "react";
import {
  CheckSquare,
  Square,
  ExternalLink,
  FileText,
  ListChecks,
  Copy,
  Check,
  ChevronDown,
  ChevronUp,
} from "lucide-react";

interface FormattedPrDescriptionProps {
  body?: string | null;
  maxHeight?: string;
  className?: string;
}

export function FormattedPrDescription({
  body,
  maxHeight = "max-h-[380px]",
  className = "",
}: FormattedPrDescriptionProps) {
  const [copied, setCopied] = useState(false);
  const [viewMode, setViewMode] = useState<"formatted" | "raw">("formatted");
  const [isExpanded, setIsExpanded] = useState(false);

  if (!body || !body.trim()) {
    return (
      <div className="p-4 rounded-xl bg-[#FAF6EE] border border-[#E8DECF] text-xs font-mono text-[#6B665F] italic">
        No pull request description provided.
      </div>
    );
  }

  const handleCopy = () => {
    navigator.clipboard.writeText(body);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  // Render raw mode
  if (viewMode === "raw") {
    return (
      <div className={`rounded-xl border border-[#E8DECF] bg-white overflow-hidden ${className}`}>
        <div className="flex items-center justify-between px-3.5 py-2 bg-[#FAF6EE] border-b border-[#E8DECF]">
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F] font-bold">
            Raw PR Markdown
          </span>
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setViewMode("formatted")}
              className="text-[10px] font-mono text-[#111111] hover:underline cursor-pointer"
            >
              Show Formatted
            </button>
            <button
              onClick={handleCopy}
              className="text-[10px] font-mono text-[#6B665F] hover:text-[#111111] flex items-center space-x-1 cursor-pointer"
            >
              {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
              <span>{copied ? "Copied" : "Copy"}</span>
            </button>
          </div>
        </div>
        <pre className="p-3.5 text-xs font-mono text-[#111111] overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-80">
          {body}
        </pre>
      </div>
    );
  }

  // Parse markdown sections and content
  const parsedSections = parsePrMarkdown(body);

  return (
    <div className={`rounded-xl border border-[#E8DECF] bg-[#FAF6EE]/40 overflow-hidden ${className}`}>
      {/* Top action bar */}
      <div className="flex items-center justify-between px-3.5 py-1.5 bg-[#FAF6EE] border-b border-[#E8DECF]">
        <div className="flex items-center space-x-1.5 text-[10px] font-mono uppercase tracking-wider text-[#6B665F] font-bold">
          <FileText className="w-3 h-3 text-[#111111]" />
          <span>PR Description</span>
        </div>
        <div className="flex items-center space-x-3">
          <button
            onClick={() => setViewMode("raw")}
            className="text-[10px] font-mono text-[#6B665F] hover:text-[#111111] cursor-pointer"
          >
            Raw View
          </button>
          <button
            onClick={handleCopy}
            className="text-[10px] font-mono text-[#6B665F] hover:text-[#111111] flex items-center space-x-1 cursor-pointer"
            title="Copy PR description"
          >
            {copied ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
            <span>{copied ? "Copied" : "Copy"}</span>
          </button>
        </div>
      </div>

      {/* Content Body */}
      <div
        className={`p-4 space-y-4 text-xs text-[#111111] overflow-y-auto ${
          isExpanded ? "max-h-none" : maxHeight
        }`}
        style={{ scrollbarWidth: "thin" }}
      >
        {parsedSections.map((sec, idx) => (
          <div key={idx} className="space-y-1.5">
            {sec.title && (
              <div className="flex items-center space-x-1.5 border-b border-[#E8DECF]/80 pb-1 pt-1">
                {sec.isChecklist ? (
                  <ListChecks className="w-3.5 h-3.5 text-[#111111]" />
                ) : (
                  <span className="w-1.5 h-1.5 rounded-full bg-[#111111]" />
                )}
                <h4 className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#111111]">
                  {sec.title}
                </h4>
              </div>
            )}

            <div className="space-y-2 pl-0.5">
              {sec.content.length === 0 ? (
                <p className="text-[11px] text-[#888888] italic">None specified</p>
              ) : (
                sec.content.map((item, itemIdx) => (
                  <React.Fragment key={itemIdx}>{renderContentItem(item)}</React.Fragment>
                ))
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Bottom expand toggle if long */}
      {parsedSections.length > 3 && (
        <div className="px-3.5 py-1.5 bg-[#FAF6EE] border-t border-[#E8DECF] flex justify-end">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="text-[10px] font-mono text-[#6B665F] hover:text-[#111111] flex items-center space-x-1 cursor-pointer"
          >
            <span>{isExpanded ? "Collapse View" : "Show Full Description"}</span>
            {isExpanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        </div>
      )}
    </div>
  );
}

// -------------------------------------------------------------
// Markdown Parser and Types
// -------------------------------------------------------------

type ContentType =
  | { type: "checkbox"; checked: boolean; text: string }
  | { type: "bullet"; text: string }
  | { type: "ordered"; num: string; text: string }
  | { type: "paragraph"; text: string }
  | { type: "code"; code: string; language?: string }
  | { type: "quote"; text: string };

interface Section {
  title: string | null;
  isChecklist?: boolean;
  content: ContentType[];
}

function parsePrMarkdown(raw: string): Section[] {
  // Strip comments: <!-- ... -->
  const stripped = raw.replace(/<!--[\s\S]*?-->/g, "").trim();
  const lines = stripped.split(/\r?\n/);

  const sections: Section[] = [];
  let currentSection: Section = { title: null, content: [] };

  let inCodeBlock = false;
  let codeBuffer: string[] = [];
  let codeLang = "";

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();

    // Check for code blocks
    if (trimmed.startsWith("```")) {
      if (!inCodeBlock) {
        inCodeBlock = true;
        codeLang = trimmed.slice(3).trim();
        codeBuffer = [];
      } else {
        inCodeBlock = false;
        currentSection.content.push({
          type: "code",
          code: codeBuffer.join("\n"),
          language: codeLang,
        });
        codeBuffer = [];
        codeLang = "";
      }
      continue;
    }

    if (inCodeBlock) {
      codeBuffer.push(line);
      continue;
    }

    // Check for headers (e.g. ### Description, ## Fixes)
    const headerMatch = trimmed.match(/^(#{1,6})\s+(.+)$/);
    if (headerMatch) {
      if (currentSection.title !== null || currentSection.content.length > 0) {
        sections.push(currentSection);
      }
      const title = headerMatch[2].trim();
      currentSection = {
        title,
        isChecklist: /checklist|checks|tasks/i.test(title),
        content: [],
      };
      continue;
    }

    if (!trimmed) {
      continue;
    }

    // Check for checklist items: - [x] or - [ ] or * [x]
    const checkboxMatch = trimmed.match(/^[-*]\s+\[([ xX])\]\s*(.*)$/);
    if (checkboxMatch) {
      const checked = checkboxMatch[1].toLowerCase() === "x";
      const text = checkboxMatch[2].trim();
      currentSection.content.push({
        type: "checkbox",
        checked,
        text,
      });
      continue;
    }

    // Check for unordered bullets: - ... or * ...
    const bulletMatch = trimmed.match(/^[-*]\s+(.*)$/);
    if (bulletMatch) {
      currentSection.content.push({
        type: "bullet",
        text: bulletMatch[1].trim(),
      });
      continue;
    }

    // Check for ordered list: 1. ...
    const orderedMatch = trimmed.match(/^(\d+)\.\s+(.*)$/);
    if (orderedMatch) {
      currentSection.content.push({
        type: "ordered",
        num: orderedMatch[1],
        text: orderedMatch[2].trim(),
      });
      continue;
    }

    // Check for blockquote: > ...
    if (trimmed.startsWith(">")) {
      currentSection.content.push({
        type: "quote",
        text: trimmed.replace(/^>\s*/, ""),
      });
      continue;
    }

    // Default paragraph
    currentSection.content.push({
      type: "paragraph",
      text: trimmed,
    });
  }

  if (currentSection.title !== null || currentSection.content.length > 0) {
    sections.push(currentSection);
  }

  // If no sections with titles found and raw text existed
  if (sections.length === 0 && stripped) {
    sections.push({
      title: "Description",
      content: [{ type: "paragraph", text: stripped }],
    });
  }

  return sections;
}

// -------------------------------------------------------------
// Component Renderers for Content Items
// -------------------------------------------------------------

function renderContentItem(item: ContentType) {
  switch (item.type) {
    case "checkbox":
      return (
        <div className="flex items-start space-x-2 py-0.5 group">
          {item.checked ? (
            <CheckSquare className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
          ) : (
            <Square className="w-3.5 h-3.5 text-[#999999] shrink-0 mt-0.5" />
          )}
          <span
            className={`leading-relaxed text-xs ${
              item.checked ? "text-[#111111] font-medium" : "text-[#6B665F]"
            }`}
          >
            {renderInlineMarkdown(item.text)}
          </span>
        </div>
      );

    case "bullet":
      return (
        <div className="flex items-start space-x-2 py-0.5">
          <span className="w-1.5 h-1.5 rounded-full bg-[#111111]/60 mt-1.5 shrink-0" />
          <span className="leading-relaxed text-xs text-[#111111] flex-1">
            {renderInlineMarkdown(item.text)}
          </span>
        </div>
      );

    case "ordered":
      return (
        <div className="flex items-start space-x-2 py-0.5">
          <span className="font-mono text-[10px] text-[#6B665F] font-bold mt-0.5 shrink-0">
            {item.num}.
          </span>
          <span className="leading-relaxed text-xs text-[#111111] flex-1">
            {renderInlineMarkdown(item.text)}
          </span>
        </div>
      );

    case "quote":
      return (
        <div className="border-l-2 border-[#111111]/30 pl-3 py-1 my-1 text-xs text-[#6B665F] italic bg-[#FAF6EE] rounded-r-md">
          {renderInlineMarkdown(item.text)}
        </div>
      );

    case "code":
      return (
        <div className="my-2 rounded-lg border border-[#E8DECF] bg-white p-3 font-mono text-xs overflow-x-auto text-[#111111]">
          {item.language && (
            <div className="text-[10px] text-[#888888] uppercase mb-1 font-bold">
              {item.language}
            </div>
          )}
          <pre className="whitespace-pre-wrap">{item.code}</pre>
        </div>
      );

    case "paragraph":
    default:
      return (
        <p className="leading-relaxed text-xs text-[#333333]">
          {renderInlineMarkdown(item.text)}
        </p>
      );
  }
}

// -------------------------------------------------------------
// Inline Markdown (Bold, Code, Links, Mentions)
// -------------------------------------------------------------

function renderInlineMarkdown(text: string): React.ReactNode[] {
  if (!text) return [];

  // Match links [text](url), raw URLs (https://...), inline code `code`, bold **text**, and #issue
  const regex = /(\[.*?\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s)]+|`[^`]+`|\*\*[^*]+\*\*|#[0-9]+)/g;
  const parts: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let keyIdx = 0;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.substring(lastIndex, match.index));
    }

    const token = match[0];

    // Markdown link: [label](url)
    if (token.startsWith("[") && token.includes("](")) {
      const linkMatch = token.match(/\[(.*?)\]\((https?:\/\/[^\s)]+)\)/);
      if (linkMatch) {
        const label = linkMatch[1];
        const url = linkMatch[2];
        parts.push(
          <a
            key={`link-${keyIdx++}`}
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-700 hover:text-blue-900 underline font-medium inline-flex items-center space-x-0.5"
          >
            <span>{label}</span>
            <ExternalLink className="w-2.5 h-2.5 ml-0.5 opacity-70" />
          </a>
        );
      }
    }
    // Raw URL: https://...
    else if (token.startsWith("http://") || token.startsWith("https://")) {
      // If it's a GitHub PR or Issue URL, display nicely
      let displayLabel = token;
      const ghMatch = token.match(/github\.com\/([^/]+\/[^/]+)\/(pull|issues)\/(\d+)/);
      if (ghMatch) {
        const repo = ghMatch[1];
        const type = ghMatch[2] === "pull" ? "PR" : "Issue";
        const num = ghMatch[3];
        displayLabel = `${repo} #${num} (${type})`;
      }

      parts.push(
        <a
          key={`url-${keyIdx++}`}
          href={token}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center space-x-1 px-1.5 py-0.5 rounded bg-blue-50 text-blue-800 border border-blue-200 hover:bg-blue-100 font-mono text-[11px] mx-0.5"
        >
          <span>{displayLabel}</span>
          <ExternalLink className="w-2.5 h-2.5" />
        </a>
      );
    }
    // Inline code: `code`
    else if (token.startsWith("`") && token.endsWith("`")) {
      parts.push(
        <code
          key={`code-${keyIdx++}`}
          className="px-1.5 py-0.5 mx-0.5 rounded bg-[#E8DECF]/60 text-[#111111] font-mono text-[11px] border border-[#E8DECF]"
        >
          {token.slice(1, -1)}
        </code>
      );
    }
    // Bold: **text**
    else if (token.startsWith("**") && token.endsWith("**")) {
      parts.push(
        <strong key={`bold-${keyIdx++}`} className="font-bold text-[#111111]">
          {token.slice(2, -2)}
        </strong>
      );
    }
    // Issue tag: #123
    else if (token.startsWith("#")) {
      parts.push(
        <span
          key={`issue-${keyIdx++}`}
          className="inline-flex items-center px-1.5 py-0.2 rounded bg-[#FAF6EE] text-[#111111] font-mono font-semibold border border-[#E8DECF] text-[11px]"
        >
          {token}
        </span>
      );
    }

    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    parts.push(text.substring(lastIndex));
  }

  return parts;
}
