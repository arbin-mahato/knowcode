"use client";

import React, { useState } from "react";
import {
  Code2,
  FileCode,
  GitBranch,
  GitCommit,
  Search,
  Sparkles,
} from "lucide-react";

interface LandingViewProps {
  onStartInvestigation: (url: string, question: string) => void;
  onExploreRepository: (url: string) => void;
  onLaunchDemo?: () => void;
}

export function LandingView({
  onStartInvestigation,
  onExploreRepository,
  onLaunchDemo: _onLaunchDemo,
}: LandingViewProps) {
  const [repoUrl, setRepoUrl] = useState("");
  const [question, setQuestion] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (repoUrl.trim()) {
      onStartInvestigation(repoUrl.trim(), question.trim());
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-12">
      {/* Hero Headline & Subheading */}
      <div className="text-center space-y-4 mb-10">
        <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-white border border-[#E8DECF] text-xs text-[#6B665F] font-mono mb-2 shadow-xs">
          <Sparkles className="w-3.5 h-3.5 text-[#111111]" />
          <span>Evidence First Repository Intelligence</span>
        </div>

        <h1 className="text-4xl md:text-5xl font-semibold tracking-tight text-[#111111] leading-tight">
          Your repository has the story. <br />
          <span className="underline decoration-[#E8DECF] decoration-wavy decoration-2">
            KnowCode connects it.
          </span>
        </h1>

        <p className="text-base text-[#6B665F] max-w-xl mx-auto font-light leading-relaxed">
          Understand code, history, issues and pull requests in one connected view.
        </p>
      </div>

      {/* Main Investigation Form */}
      <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 md:p-8 shadow-sm mb-12">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-mono uppercase tracking-wider text-[#6B665F] mb-1.5">
              Repository URL
            </label>
            <div className="flex items-center px-3.5 py-2.5 rounded-xl border border-[#E8DECF] bg-[#FAF6EE] focus-within:border-[#111111] transition-colors">
              <GitBranch className="w-4 h-4 text-[#6B665F] mr-2 shrink-0" />
              <input
                type="text"
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                placeholder="https://github.com/owner/repository"
                className="w-full bg-transparent border-none outline-none text-xs md:text-sm font-mono text-[#111111] placeholder:text-[#6B665F]"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-mono uppercase tracking-wider text-[#6B665F] mb-1.5">
              Question / Context
            </label>
            <div className="flex items-center px-3.5 py-2.5 rounded-xl border border-[#E8DECF] bg-[#FAF6EE] focus-within:border-[#111111] transition-colors">
              <Search className="w-4 h-4 text-[#6B665F] mr-2 shrink-0" />
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Why does this function exist?"
                className="w-full bg-transparent border-none outline-none text-xs md:text-sm text-[#111111] placeholder:text-[#6B665F]"
              />
            </div>
          </div>

          <div className="pt-2 flex flex-col sm:flex-row items-center gap-3">
            <button
              type="submit"
              className="w-full sm:w-auto flex-1 flex items-center justify-center space-x-2 px-6 py-3 bg-[#111111] hover:bg-black text-white text-xs md:text-sm font-medium rounded-xl transition-all shadow-sm cursor-pointer"
            >
              <Sparkles className="w-4 h-4" />
              <span>INVESTIGATE</span>
            </button>

            <button
              type="button"
              onClick={() => onExploreRepository(repoUrl)}
              className="w-full sm:w-auto px-5 py-3 bg-white hover:bg-[#F5EFE4] text-[#111111] border border-[#E8DECF] text-xs md:text-sm font-medium rounded-xl transition-all cursor-pointer"
            >
              Browse Code
            </button>
          </div>
        </form>

      </div>

      {/* Three Pillar Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-12">
        <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
          <div className="w-8 h-8 rounded-lg bg-[#F5EFE4] border border-[#E8DECF] flex items-center justify-center mb-3">
            <FileCode className="w-4 h-4 text-[#111111]" />
          </div>
          <h3 className="text-sm font-semibold text-[#111111] mb-1">
            Deterministic Code Parsing
          </h3>
          <p className="text-xs text-[#6B665F] leading-relaxed">
            Tree-sitter extracts classes, functions, and symbols across Python, JS, TS, Java, and Go without hallucination.
          </p>
        </div>

        <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
          <div className="w-8 h-8 rounded-lg bg-[#F5EFE4] border border-[#E8DECF] flex items-center justify-center mb-3">
            <GitCommit className="w-4 h-4 text-[#111111]" />
          </div>
          <h3 className="text-sm font-semibold text-[#111111] mb-1">
            Provenance Graph
          </h3>
          <p className="text-xs text-[#6B665F] leading-relaxed">
            Connects Issues → PRs → Commits → Files → Functions with line-range diff analysis and exact citations.
          </p>
        </div>

        <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
          <div className="w-8 h-8 rounded-lg bg-[#F5EFE4] border border-[#E8DECF] flex items-center justify-center mb-3">
            <Code2 className="w-4 h-4 text-[#111111]" />
          </div>
          <h3 className="text-sm font-semibold text-[#111111] mb-1">
            Grounded Investigation
          </h3>
          <p className="text-xs text-[#6B665F] leading-relaxed">
            The AI runs 25 deterministic repository tools first, and only then summarizes why code exists and what to know before editing.
          </p>
        </div>
      </div>

    </div>
  );
}
