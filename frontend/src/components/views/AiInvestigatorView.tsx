"use client";

import React, { useState } from "react";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Copy,
  GitPullRequest,
  Send,
  Sparkles,
  TestTube2,
  Wrench,
} from "lucide-react";
import { StepLoader } from "@/components/common/StepLoader";
import { investigateQuery } from "@/lib/api";
import { InvestigationResult, SymbolItem } from "@/lib/types";

function isUnverified(content?: string): boolean {
  if (!content) return true;
  const trimmed = content.trim().toLowerCase();
  if (
    trimmed === "i couldn't verify this from the repository." ||
    trimmed === "i couldn't verify this from the repository" ||
    trimmed.startsWith("i couldn't verify this from the repository") ||
    trimmed.startsWith("i couldn't verify related symbols") ||
    trimmed.startsWith("no indexed") ||
    trimmed.startsWith("no recorded") ||
    trimmed === "none recorded." ||
    trimmed === "none." ||
    trimmed === "not recorded" ||
    trimmed.startsWith("do not edit based on this answer; the repository evidence is not available")
  ) {
    return true;
  }
  return false;
}

function CodeSnippetBlock({
  code,
  language = "code",
}: {
  code: string;
  language?: string;
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const displayLang = (language || "code").trim().toUpperCase();

  return (
    <div className="my-2.5 rounded-xl border border-[#2D2D2D] bg-[#141414] overflow-hidden text-xs shadow-md">
      <div className="flex items-center justify-between px-3.5 py-1.5 bg-[#1F1F1F] border-b border-[#2D2D2D]">
        <div className="flex items-center space-x-2">
          <span className="w-2 h-2 rounded-full bg-red-400/80 inline-block" />
          <span className="w-2 h-2 rounded-full bg-amber-400/80 inline-block" />
          <span className="w-2 h-2 rounded-full bg-emerald-400/80 inline-block" />
          <span className="text-[10px] font-mono tracking-wider text-[#A0A0A0] ml-2 font-semibold">
            {displayLang}
          </span>
        </div>
        <button
          onClick={handleCopy}
          type="button"
          className="flex items-center space-x-1.5 px-2 py-0.5 rounded text-[11px] font-mono text-[#A0A0A0] hover:text-white hover:bg-[#2A2A2A] transition-colors cursor-pointer"
          title="Copy snippet"
        >
          {copied ? (
            <>
              <Check className="w-3 h-3 text-emerald-400" />
              <span className="text-emerald-400 font-medium">Copied!</span>
            </>
          ) : (
            <>
              <Copy className="w-3 h-3 text-[#A0A0A0]" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <div className="overflow-x-auto p-3.5 font-mono text-[11.5px] leading-relaxed text-[#50FA7B] bg-[#141414]">
        <pre className="m-0 font-mono whitespace-pre">
          <code>{code}</code>
        </pre>
      </div>
    </div>
  );
}

function renderInlineElements(text: string): React.ReactNode {
  const regex = /(\[VERIFIED FACT\]|\[INFERENCE\]|\[POSSIBLE RELATIONSHIP\]|`[^`]+`|\*\*[^*]+\*\*)/g;
  const parts = text.split(regex);

  return parts.map((part, i) => {
    if (!part) return null;
    if (part === "[VERIFIED FACT]") {
      return (
        <span
          key={i}
          className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-emerald-100 text-emerald-800 border border-emerald-300 mr-1.5 align-middle"
        >
          VERIFIED
        </span>
      );
    }
    if (part === "[INFERENCE]") {
      return (
        <span
          key={i}
          className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-amber-100 text-amber-900 border border-amber-300 mr-1.5 align-middle"
        >
          INFERENCE
        </span>
      );
    }
    if (part === "[POSSIBLE RELATIONSHIP]") {
      return (
        <span
          key={i}
          className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-blue-100 text-blue-900 border border-blue-300 mr-1.5 align-middle"
        >
          POSSIBLE
        </span>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length >= 2) {
      const code = part.slice(1, -1);
      return (
        <code
          key={i}
          className="px-1.5 py-0.5 rounded bg-[#ECE5D8] border border-[#DDD5C7] text-[11px] font-mono text-[#111111] font-medium"
        >
          {code}
        </code>
      );
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length >= 4) {
      const boldText = part.slice(2, -2);
      return (
        <strong key={i} className="font-semibold text-[#111111]">
          {boldText}
        </strong>
      );
    }
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

function renderTextParagraphs(text: string): React.ReactNode {
  const lines = text.split("\n");
  const paragraphs: React.ReactNode[] = [];
  let currentList: { type: "ul" | "ol"; items: string[] } | null = null;

  const flushList = (keyPrefix: number) => {
    if (!currentList) return;
    if (currentList.type === "ul") {
      paragraphs.push(
        <ul key={`list-${keyPrefix}`} className="space-y-1.5 my-2 pl-1">
          {currentList.items.map((item, idx) => (
            <li key={idx} className="flex items-start space-x-2 text-xs">
              <span className="w-1.5 h-1.5 rounded-full bg-[#111111]/70 mt-1.5 shrink-0" />
              <span className="flex-1 leading-relaxed">{renderInlineElements(item)}</span>
            </li>
          ))}
        </ul>
      );
    } else {
      paragraphs.push(
        <ol key={`list-${keyPrefix}`} className="space-y-1.5 my-2 pl-1">
          {currentList.items.map((item, idx) => (
            <li key={idx} className="flex items-start space-x-2 text-xs">
              <span className="font-mono text-[10px] text-[#6B665F] font-bold mt-0.5 shrink-0">
                {idx + 1}.
              </span>
              <span className="flex-1 leading-relaxed">{renderInlineElements(item)}</span>
            </li>
          ))}
        </ol>
      );
    }
    currentList = null;
  };

  lines.forEach((line, lineIdx) => {
    const trimmed = line.trim();
    if (!trimmed) {
      flushList(lineIdx);
      return;
    }

    if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
      const itemText = trimmed.slice(2);
      if (!currentList || currentList.type !== "ul") {
        flushList(lineIdx);
        currentList = { type: "ul", items: [] };
      }
      currentList.items.push(itemText);
      return;
    }

    const olMatch = trimmed.match(/^(\d+)\.\s+(.*)/);
    if (olMatch) {
      const itemText = olMatch[2];
      if (!currentList || currentList.type !== "ol") {
        flushList(lineIdx);
        currentList = { type: "ol", items: [] };
      }
      currentList.items.push(itemText);
      return;
    }

    flushList(lineIdx);
    paragraphs.push(
      <p key={`p-${lineIdx}`} className="leading-relaxed">
        {renderInlineElements(trimmed)}
      </p>
    );
  });

  flushList(lines.length);
  return paragraphs;
}

export function FormattedMarkdown({ content }: { content: string }) {
  if (!content) return null;

  // Split content by code blocks ```lang ... ```
  const codeBlockRegex = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
  const elements: React.ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  let blockIdx = 0;
  while ((match = codeBlockRegex.exec(content)) !== null) {
    const textBefore = content.substring(lastIndex, match.index);
    if (textBefore.trim()) {
      elements.push(
        <div key={`text-${blockIdx++}`} className="space-y-1.5 leading-relaxed text-xs text-[#111111]">
          {renderTextParagraphs(textBefore)}
        </div>
      );
    }

    const language = match[1] || "code";
    const code = match[2].replace(/\n$/, "");
    elements.push(
      <CodeSnippetBlock
        key={`code-${blockIdx++}`}
        language={language}
        code={code}
      />
    );

    lastIndex = match.index + match[0].length;
  }

  const remainingText = content.substring(lastIndex);
  if (remainingText.trim()) {
    elements.push(
      <div key={`text-${blockIdx++}`} className="space-y-1.5 leading-relaxed text-xs text-[#111111]">
        {renderTextParagraphs(remainingText)}
      </div>
    );
  }

  return <div className="space-y-2">{elements}</div>;
}

interface AiInvestigatorViewProps {
  repositoryId?: string;
  repositoryName?: string;
  symbols?: SymbolItem[];
  initialQuestion?: string;
  initialSymbol?: string;
  onNavigateToContributor?: (symbolName?: string) => void;
}

export function AiInvestigatorView({
  repositoryId,
  repositoryName = "No repository selected",
  symbols = [],
  initialQuestion = "",
  initialSymbol = "",
  onNavigateToContributor,
}: AiInvestigatorViewProps) {
  const [question, setQuestion] = useState(initialQuestion);
  const [targetSymbol, setTargetSymbol] = useState(initialSymbol);
  const [isLoading, setIsLoading] = useState(false);
  const [result, setResult] = useState<InvestigationResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showFullTrace, setShowFullTrace] = useState(true);
  const [showAllSections, setShowAllSections] = useState(false);

  const hasAutoRunRef = React.useRef(false);

  React.useEffect(() => {
    if (initialQuestion) setQuestion(initialQuestion);
  }, [initialQuestion]);

  React.useEffect(() => {
    if (initialSymbol) setTargetSymbol(initialSymbol);
  }, [initialSymbol]);

  React.useEffect(() => {
    if (initialQuestion && repositoryId && !hasAutoRunRef.current) {
      hasAutoRunRef.current = true;
      setIsLoading(true);
      setResult(null);
      setError(null);

      investigateQuery(
        repositoryId,
        initialQuestion,
        initialSymbol ? { symbol_name: initialSymbol } : undefined
      )
        .then((data) => setResult(data))
        .catch((requestError) => {
          setError(requestError instanceof Error ? requestError.message : "Investigation request failed.");
        })
        .finally(() => setIsLoading(false));
    }
  }, [initialQuestion, initialSymbol, repositoryId]);

  const activeSymbols = symbols;

  const handleInvestigate = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!question.trim() || !repositoryId) return;

    setIsLoading(true);
    setResult(null);
    setError(null);

    try {
      const data = await investigateQuery(
        repositoryId,
        question,
        targetSymbol ? { symbol_name: targetSymbol } : undefined
      );
      setResult(data);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Investigation request failed.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col md:flex-row overflow-hidden bg-[#F5EFE4]">
      {/* 1. LEFT COLUMN: Repository Context (280px) */}
      <div className="w-full md:w-72 border-r border-[#E8DECF] bg-white flex flex-col shrink-0 p-4 space-y-5 overflow-y-auto">
        <div>
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F]">
            Investigation Target
          </span>
          <h3 className="text-sm font-bold font-mono text-[#111111] mt-0.5 truncate">
            {repositoryName}
          </h3>
          <p className="text-[11px] text-[#6B665F] mt-1">
            Repository Intelligence & Provenance
          </p>
        </div>

        {/* Target Symbol Picker */}
        <div className="space-y-1.5">
          <label className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider block">
            Indexed Symbols ({activeSymbols.length})
          </label>
          <div className="space-y-1 max-h-56 overflow-y-auto">
            {activeSymbols.slice(0, 15).map((s) => (
              <button
                key={s.id}
                onClick={() => {
                  setTargetSymbol(s.name);
                  setQuestion(`Why does ${s.name}() exist?`);
                }}
                className={`w-full text-left p-2 rounded-lg text-xs font-mono transition-colors border cursor-pointer ${
                  targetSymbol === s.name
                    ? "bg-[#FAF6EE] border-[#111111] font-semibold text-[#111111]"
                    : "border-[#E8DECF] hover:bg-[#FAF6EE] text-[#6B665F]"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="truncate">{s.name}()</span>
                  <span className="text-[9px] uppercase ml-1 shrink-0">{s.symbol_type}</span>
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Prompt presets */}
        <div className="space-y-2 pt-2 border-t border-[#E8DECF]">
          <span className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider block">
            Suggested Inquiries
          </span>
          <div className="space-y-1">
            {[
              "Why does this symbol exist?",
              "Why was this code changed?",
              "What should I know before editing this symbol?",
              "Show related pull requests and issues",
            ].map((q, idx) => (
              <button
                key={idx}
                onClick={() => {
                  setQuestion(q);
                }}
                className="w-full text-left p-2 rounded-lg text-[11px] bg-[#FAF6EE] hover:bg-[#E8DECF] text-[#111111] border border-[#E8DECF] transition-colors leading-tight"
              >
                {q}
              </button>
            ))}
          </div>
        </div>

        {/* Action Shortcut to Contributor Copilot */}
        {onNavigateToContributor && (
          <div className="pt-2 border-t border-[#E8DECF]">
            <button
              onClick={() => onNavigateToContributor(targetSymbol)}
              className="w-full p-2.5 rounded-xl bg-[#FAF6EE] border border-[#E8DECF] hover:border-[#111111] text-[#111111] text-xs font-semibold flex items-center justify-between transition-all cursor-pointer shadow-2xs"
            >
              <div className="flex items-center space-x-2">
                <Wrench className="w-3.5 h-3.5 text-[#111111]" />
                <span>Prepare Before I Edit</span>
              </div>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Grounding Policy Notice */}
        <div className="mt-auto pt-3 border-t border-[#E8DECF] text-[10px] text-[#6B665F] font-mono leading-tight space-y-1">
          <p className="font-semibold text-[#111111]">Evidence First Grounding:</p>
          <p>Every answer is rooted in extracted AST symbols, commit diffs, linked issues, and peer reviews.</p>
        </div>
      </div>

      {/* 2. CENTER COLUMN: Conversation & Investigation Output (Flex-1) */}
      <div className="flex-1 flex flex-col overflow-hidden bg-[#FAF6EE]">
        {/* Messages / Output Scroll Area */}
        <div className="flex-1 overflow-y-auto p-4 md:p-6 space-y-6">
          {/* User Question Bubble */}
          <div className="flex items-start space-x-3 max-w-2xl">
            <div className="w-7 h-7 rounded-full bg-[#E8DECF] text-[#111111] flex items-center justify-center text-xs font-mono shrink-0">
              U
            </div>
            <div className="bg-white border border-[#E8DECF] rounded-2xl p-4 shadow-2xs">
              <p className="text-xs text-[#6B665F] font-mono uppercase tracking-wider mb-1">
                Investigation Query
              </p>
              <p className="text-sm font-medium text-[#111111]">{question}</p>
            </div>
          </div>

          {/* Real-time Investigation Trace while loading */}
          {isLoading && (
            <div className="max-w-2xl pl-10">
              <StepLoader title="Investigating Repository Evidence" />
            </div>
          )}

          {error && (
            <div className="max-w-3xl ml-10 p-4 rounded-xl border border-red-200 bg-red-50 text-xs text-red-900">
              <p className="font-semibold">Investigation could not be completed</p>
              <p className="mt-1 whitespace-pre-wrap">{error}</p>
            </div>
          )}

          {/* Synthesized Grounded Answer */}
          {result && (
            <div className="flex items-start space-x-3 max-w-3xl">
              <div className="w-7 h-7 rounded-full bg-[#111111] text-white flex items-center justify-center text-xs font-bold shrink-0">
                KC
              </div>

              <div className="flex-1 bg-white border border-[#E8DECF] rounded-2xl p-5 md:p-6 shadow-xs space-y-6">
                {/* Header */}
                <div className="flex items-center justify-between pb-3 border-b border-[#E8DECF]">
                  <div className="flex items-center space-x-2">
                    <Sparkles className="w-4 h-4 text-[#111111]" />
                    <span className="text-xs font-semibold text-[#111111]">
                      Grounded Answer
                    </span>
                    {result.cached && (
                      <span className="text-[9px] font-mono bg-[#FAF6EE] border border-[#E8DECF] px-1.5 py-0.2 rounded text-[#6B665F]">
                        Cached
                      </span>
                    )}
                  </div>

                  <button
                    onClick={() => navigator.clipboard.writeText(result.answer)}
                    className="p-1 text-[#6B665F] hover:text-[#111111] transition-colors cursor-pointer"
                    title="Copy full markdown"
                  >
                    <Copy className="w-3.5 h-3.5" />
                  </button>
                </div>

                {/* 10-Step Investigation Trace Accordion */}
                <div className="border border-[#E8DECF] rounded-xl bg-[#FAF6EE] overflow-hidden">
                  <button
                    onClick={() => setShowFullTrace(!showFullTrace)}
                    className="w-full px-4 py-2.5 flex items-center justify-between text-xs font-mono text-[#111111] hover:bg-[#E8DECF]/50 transition-colors cursor-pointer"
                  >
                    <div className="flex items-center space-x-2">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                      <span className="font-semibold">Investigation Trace ({result.trace?.length || 10} verified steps)</span>
                    </div>
                    {showFullTrace ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </button>

                  {showFullTrace && (
                    <div className="p-3 border-t border-[#E8DECF] space-y-1.5 bg-white">
                      {(result.trace || []).map((t: any, idx: number) => (
                        <div key={idx} className="flex items-start space-x-2 text-xs">
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                          <div>
                            <span className="font-mono font-medium text-[#111111]">{t.step}</span>
                            {t.details && (
                              <span className="text-[11px] text-[#6B665F] ml-2 font-mono">
                                — {t.details}
                              </span>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Evidence summary */}
                <div className="p-3.5 rounded-xl bg-[#FAF6EE] border border-[#E8DECF] space-y-2">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F] block font-bold">
                    Connected Provenance Chain
                  </span>
                  <p className="text-xs font-mono text-[#111111]">
                    {result.evidence.symbols.length} symbols, {result.evidence.files.length} files, {result.evidence.commits.length} commits, {result.evidence.pull_requests.length} pull requests, and {result.evidence.issues.length} issues.
                  </p>
                </div>

                {/* Full structured answer from the backend */}
                <div className="space-y-4 text-xs text-[#111111]">
                  {(() => {
                    const allSections: [string, string][] = [
                      ["What It Does", result.sections?.what_it_does || ""],
                      ["Why It Exists", result.sections?.why_it_exists || ""],
                      ["Historical Context & Motivation", result.sections?.history || ""],
                      ["Related Code", result.sections?.related_code || ""],
                      ["Related Commits", result.sections?.related_commits || ""],
                      ["Related Pull Requests", result.sections?.related_prs || ""],
                      ["Related Issues", result.sections?.related_issues || ""],
                      ["Review Context", result.sections?.review_context || ""],
                      ["What To Know Before Editing", result.sections?.what_to_know_before_editing || ""],
                      ["Evidence", result.sections?.evidence || ""],
                    ];

                    const verifiedSections = allSections.filter(
                      ([_, content]) => Boolean(content && !isUnverified(content))
                    );
                    const unverifiedSections = allSections.filter(
                      ([_, content]) => Boolean(content && isUnverified(content))
                    );

                    const sectionsToDisplay = showAllSections
                      ? allSections.filter(([_, content]) => Boolean(content))
                      : verifiedSections.length > 0
                      ? verifiedSections
                      : allSections.filter(([_, content]) => Boolean(content));

                    return (
                      <>
                        {sectionsToDisplay.map(([title, content]) => (
                          <div key={title} className="space-y-1.5">
                            <div className="flex items-center justify-between">
                              <h4 className="font-mono text-[10px] uppercase tracking-wider text-[#6B665F] font-bold">
                                {title}
                              </h4>
                              {isUnverified(content) && (
                                <span className="text-[10px] font-mono text-[#999999] px-1.5 py-0.5 border border-[#E8DECF] rounded">
                                  Unverified
                                </span>
                              )}
                            </div>
                            <div className="leading-relaxed bg-[#FAF6EE] p-3.5 rounded-xl border border-[#E8DECF]">
                              <FormattedMarkdown content={content} />
                            </div>
                          </div>
                        ))}

                        {unverifiedSections.length > 0 && verifiedSections.length > 0 && (
                          <div className="pt-2 flex items-center justify-between border-t border-[#E8DECF]/60 text-xs">
                            <span className="text-[11px] text-[#6B665F] font-mono">
                              {showAllSections
                                ? `Showing all ${allSections.length} sections (${unverifiedSections.length} unverified).`
                                : `${unverifiedSections.length} unverified sections hidden for clarity.`}
                            </span>
                            <button
                              type="button"
                              onClick={() => setShowAllSections(!showAllSections)}
                              className="text-[11px] font-mono font-medium text-[#111111] hover:underline cursor-pointer"
                            >
                              {showAllSections ? "Hide unverified sections" : "Show all sections"}
                            </button>
                          </div>
                        )}
                      </>
                    );
                  })()}
                </div>

                {/* Next Step Call-to-Action */}
                {onNavigateToContributor && (
                  <div className="pt-4 border-t border-[#E8DECF] flex flex-col sm:flex-row items-center justify-between gap-3">
                    <p className="text-xs text-[#6B665F]">
                      Ready to modify this function or fix a related issue?
                    </p>
                    <button
                      type="button"
                      onClick={() => onNavigateToContributor(targetSymbol)}
                      className="px-4 py-2 bg-[#111111] hover:bg-black text-white text-xs font-semibold rounded-xl flex items-center space-x-2 transition-all shadow-xs cursor-pointer"
                    >
                      <span>Prepare Me Before I Edit</span>
                      <ArrowRight className="w-3.5 h-3.5 text-amber-300" />
                    </button>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Input Bar at Bottom */}
        <div className="p-4 bg-white border-t border-[#E8DECF]">
          <form
            onSubmit={handleInvestigate}
            className="flex items-center space-x-2"
          >
            <div className="flex-1 flex items-center px-4 py-2.5 rounded-xl border border-[#E8DECF] bg-[#FAF6EE] focus-within:border-[#111111] transition-colors">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask any question about this repository..."
                className="w-full bg-transparent border-none outline-none text-xs md:text-sm text-[#111111] placeholder:text-[#6B665F]"
              />
            </div>
            <button
              type="submit"
              disabled={isLoading}
              className="px-5 py-2.5 bg-[#111111] hover:bg-black text-white text-xs font-medium rounded-xl transition-colors flex items-center space-x-1.5 shrink-0 disabled:opacity-50 cursor-pointer"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Ask</span>
            </button>
          </form>
        </div>
      </div>

      {/* 3. RIGHT COLUMN: Deterministic Repository Evidence (320px) */}
      <div className="w-full md:w-80 border-l border-[#E8DECF] bg-white flex flex-col shrink-0 p-4 space-y-4 overflow-y-auto">
        <div className="flex items-center justify-between pb-2 border-b border-[#E8DECF]">
          <h3 className="text-xs font-semibold text-[#111111] uppercase tracking-wider font-mono">
            Repository Evidence
          </h3>
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#FAF6EE] border border-[#E8DECF] text-[#6B665F]">
            Deterministic
          </span>
        </div>

        {/* Verified Commits */}
        <div>
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F] block mb-1.5">
            Verified Commits
          </span>
          <div className="space-y-1.5">
            {(result?.evidence?.commits || []).length > 0 ? (
              result?.evidence?.commits.map((c: any, idx: number) => (
                <div
                  key={idx}
                  className="p-2.5 rounded-lg border border-[#E8DECF] bg-[#FAF6EE] text-xs space-y-1"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] font-bold text-[#111111]">
                      {c.sha.slice(0, 8)}
                    </span>
                    <span className="text-[10px] text-[#6B665F]">
                      {c.date ? new Date(c.date).toLocaleDateString() : "Verified"}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#111111] leading-tight line-clamp-2">
                    {c.message}
                  </p>
                </div>
              ))
            ) : (
              <p className="text-[11px] text-[#6B665F] italic">
                Gathered upon investigation query.
              </p>
            )}
          </div>
        </div>

        {/* Verified PRs */}
        <div className="pt-2 border-t border-[#E8DECF]">
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F] block mb-1.5">
            Verified Pull Requests
          </span>
          <div className="space-y-1.5">
            {(result?.evidence?.pull_requests || []).length > 0 ? (
              result?.evidence?.pull_requests.map((p: any, idx: number) => (
                <div
                  key={idx}
                  className="flex items-start space-x-2 p-2 rounded-lg border border-[#E8DECF] text-xs bg-[#FAF6EE]"
                >
                  <GitPullRequest className="w-3.5 h-3.5 text-[#111111] mt-0.5 shrink-0" />
                  <div>
                    <span className="font-bold text-[#111111]">PR #{p.number}</span>
                    <p className="text-[11px] text-[#6B665F] leading-tight mt-0.5">
                      {p.title}
                    </p>
                  </div>
                </div>
              ))
            ) : (
              <p className="text-[11px] text-[#6B665F] italic">
                No connected PRs cited yet.
              </p>
            )}
          </div>
        </div>

        {/* Verified Tests */}
        <div className="pt-2 border-t border-[#E8DECF]">
          <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F] block mb-1.5">
            Verified Tests
          </span>
          <div className="space-y-1.5">
            {(result?.evidence?.tests || []).length > 0 ? (
              result?.evidence?.tests.map((t: any, idx: number) => (
                <div
                  key={idx}
                  className="flex items-center space-x-2 p-2 rounded-lg border border-[#E8DECF] text-xs bg-[#FAF6EE]"
                >
                  <TestTube2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                  <span className="font-mono text-[11px] truncate">{t.name || t.path}</span>
                </div>
              ))
            ) : (
              <p className="text-[11px] text-[#6B665F] italic">
                No test suites cited yet.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
