"use client";

import React from "react";
import {
  AlertTriangle,
  Clock,
  Code2,
  FileQuestion,
  HelpCircle,
  RefreshCw,
  SearchX,
  ServerOff,
} from "lucide-react";

export type ErrorType =
  | "repo_not_found"
  | "still_indexing"
  | "no_evidence"
  | "function_not_found"
  | "rate_limit"
  | "ai_unavailable"
  | "partial_data";

interface ErrorStateProps {
  type: ErrorType;
  customMessage?: string;
  onRetry?: () => void;
  actionLabel?: string;
}

const ERROR_CONFIGS: Record<
  ErrorType,
  {
    title: string;
    description: string;
    icon: React.ElementType;
    badge: string;
  }
> = {
  repo_not_found: {
    title: "Repository Not Found",
    description:
      "The specified repository could not be located or accessed. Verify that the URL is public or authentication credentials are valid.",
    icon: SearchX,
    badge: "404 Not Found",
  },
  still_indexing: {
    title: "Repository Is Still Indexing",
    description:
      "Tree-sitter AST parsing and provenance graph linking are currently processing background chunks. Results will populate automatically.",
    icon: Clock,
    badge: "Indexing in Progress",
  },
  no_evidence: {
    title: "No Repository Evidence Found",
    description:
      "The investigation engine found zero deterministic records matching your query across commits, pull requests, issues, or tests.",
    icon: HelpCircle,
    badge: "Unverified Claim",
  },
  function_not_found: {
    title: "Function or Symbol Not Found",
    description:
      "No matching function, class, or method was found in the indexed syntax tree. Try browsing the directory tree or searching by file path.",
    icon: Code2,
    badge: "Symbol Missing",
  },
  rate_limit: {
    title: "GitHub API Rate Limit Reached",
    description:
      "The ingestion pipeline exceeded standard GitHub API limits. Please provide a GITHUB_TOKEN or wait for the hourly reset window.",
    icon: AlertTriangle,
    badge: "429 Rate Limit",
  },
  ai_unavailable: {
    title: "Groq Reasoning Unavailable",
    description:
      "Unable to establish connection to Groq API. Deterministic repository evidence is displayed directly below without LLM reasoning.",
    icon: ServerOff,
    badge: "Offline Synthesis",
  },
  partial_data: {
    title: "Partial Evidence Available",
    description:
      "Some commits or pull request reviews could not be linked due to incomplete history or shallow clone boundaries.",
    icon: FileQuestion,
    badge: "Incomplete Graph",
  },
};

export function ErrorState({
  type,
  customMessage,
  onRetry,
  actionLabel = "Try Again",
}: ErrorStateProps) {
  const config = ERROR_CONFIGS[type];
  const Icon = config.icon;

  return (
    <div className="w-full max-w-md mx-auto p-6 bg-white border border-[#E8DECF] rounded-xl text-center shadow-sm">
      <div className="inline-flex items-center justify-center w-12 h-12 rounded-full bg-[#F5EFE4] text-[#111111] mb-4 border border-[#E8DECF]">
        <Icon className="w-6 h-6" />
      </div>

      <div className="mb-2">
        <span className="inline-block px-2.5 py-0.5 text-[11px] font-mono uppercase tracking-wider text-[#6B665F] bg-[#F5EFE4] rounded-full border border-[#E8DECF]">
          {config.badge}
        </span>
      </div>

      <h3 className="text-base font-semibold text-[#111111] mb-1">
        {config.title}
      </h3>

      <p className="text-xs text-[#6B665F] mb-6 leading-relaxed">
        {customMessage || config.description}
      </p>

      {onRetry && (
        <button
          onClick={onRetry}
          className="inline-flex items-center space-x-2 px-4 py-2 bg-[#111111] text-white text-xs font-medium rounded-lg hover:bg-black transition-colors"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>{actionLabel}</span>
        </button>
      )}
    </div>
  );
}
