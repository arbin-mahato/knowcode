"use client";

import React, { useMemo } from "react";
import {
  BookOpen,
  Calendar,
  CheckCircle2,
  Code2,
  FileCode2,
  FolderGit2,
  GitBranch,
  GitCommit,
  GitPullRequest,
  Package,
  Sparkles,
  Users,
  ArrowRight,
} from "lucide-react";
import { CommitItem, FileItem, RepositorySummary } from "@/lib/types";

interface RepositoryViewProps {
  repository: RepositorySummary | null;
  files?: FileItem[];
  commits?: CommitItem[];
  onNavigateToCode?: () => void;
  onNavigateToHistory?: () => void;
  onNavigateToInvestigator?: () => void;
}

export function RepositoryView({
  repository,
  files = [],
  commits = [],
  onNavigateToCode,
  onNavigateToHistory,
  onNavigateToInvestigator,
}: RepositoryViewProps) {
  // Top contributors derived from real commits
  const topContributors = useMemo(() => {
    const map = new Map<string, { name: string; count: number; email?: string }>();
    for (const c of commits) {
      if (!c.author_name) continue;
      const cur = map.get(c.author_name) || { name: c.author_name, count: 0, email: c.author_email };
      cur.count++;
      map.set(c.author_name, cur);
    }
    return Array.from(map.values())
      .sort((a, b) => b.count - a.count)
      .slice(0, 6);
  }, [commits]);

  // Derived top packages/modules from files
  const topModules = useMemo(() => {
    const map = new Map<string, { name: string; count: number; languages: Set<string> }>();
    for (const f of files) {
      const parts = f.path.split("/");
      const moduleName = parts.length > 1 ? parts[0] : "root";
      const cur = map.get(moduleName) || { name: moduleName, count: 0, languages: new Set<string>() };
      cur.count++;
      if (f.language) cur.languages.add(f.language);
      map.set(moduleName, cur);
    }
    return Array.from(map.values())
      .map((m) => ({ ...m, languages: Array.from(m.languages) }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 6);
  }, [files]);

  if (!repository) {
    return (
      <div className="max-w-6xl mx-auto px-4 py-16 text-center text-[#6B665F]">
        <p className="text-sm font-mono">No repository loaded.</p>
      </div>
    );
  }

  const stats = repository.stats || {
    files_count: 0,
    symbols_count: 0,
    commits_count: 0,
    issues_count: 0,
    prs_count: 0,
    contributors_count: 0,
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-8">
      {/* Repository Header Card */}
      <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-[#E8DECF]">
          <div className="space-y-1">
            <div className="flex items-center space-x-2">
              <span className="text-xs font-mono uppercase tracking-wider text-[#6B665F]">
                Owner / Repository
              </span>
              <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 text-[10px] font-mono uppercase">
                <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                <span>{repository.status}</span>
              </span>
            </div>
            <h1 className="text-2xl font-bold text-[#111111] font-mono tracking-tight flex items-center space-x-2">
              <FolderGit2 className="w-6 h-6 text-[#111111]" />
              <span>
                {repository.owner}/{repository.name}
              </span>
            </h1>
            {repository.description && (
              <p className="text-xs text-[#6B665F] max-w-2xl">{repository.description}</p>
            )}
          </div>

          <div className="flex items-center space-x-2.5 shrink-0">
            {onNavigateToInvestigator && (
              <button
                onClick={onNavigateToInvestigator}
                className="flex items-center space-x-1.5 px-4 py-2 bg-[#111111] hover:bg-black text-white text-xs font-medium rounded-xl transition-all shadow-sm"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>Ask Investigator</span>
              </button>
            )}
            {onNavigateToCode && (
              <button
                onClick={onNavigateToCode}
                className="flex items-center space-x-1.5 px-4 py-2 bg-white hover:bg-[#F5EFE4] text-[#111111] border border-[#E8DECF] text-xs font-medium rounded-xl transition-all"
              >
                <Code2 className="w-3.5 h-3.5" />
                <span>Explore Code</span>
              </button>
            )}
          </div>
        </div>

        {/* Metadata pills */}
        <div className="pt-4 flex flex-wrap items-center gap-4 text-xs font-mono text-[#6B665F]">
          <div className="flex items-center space-x-1.5">
            <GitBranch className="w-3.5 h-3.5" />
            <span>branch: {repository.default_branch}</span>
          </div>
          <div className="flex items-center space-x-1.5">
            <Calendar className="w-3.5 h-3.5" />
            <span>
              indexed: {repository.last_indexed_at ? new Date(repository.last_indexed_at).toLocaleDateString() : "Ready"}
            </span>
          </div>
          <div className="flex items-center space-x-1.5">
            <Package className="w-3.5 h-3.5" />
            <span>engine: Tree-sitter + pgvector</span>
          </div>
        </div>
      </div>

      {/* Numerical Metrics Grid */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
          <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
            <FileCode2 className="w-4 h-4" />
            <span className="text-[11px] font-mono uppercase">Files</span>
          </div>
          <p className="text-xl font-bold font-mono text-[#111111]">
            {stats.files_count.toLocaleString()}
          </p>
        </div>

        <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
          <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
            <Code2 className="w-4 h-4" />
            <span className="text-[11px] font-mono uppercase">Symbols</span>
          </div>
          <p className="text-xl font-bold font-mono text-[#111111]">
            {stats.symbols_count.toLocaleString()}
          </p>
        </div>

        <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
          <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
            <GitCommit className="w-4 h-4" />
            <span className="text-[11px] font-mono uppercase">Commits</span>
          </div>
          <p className="text-xl font-bold font-mono text-[#111111]">
            {stats.commits_count.toLocaleString()}
          </p>
        </div>

        <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
          <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
            <BookOpen className="w-4 h-4" />
            <span className="text-[11px] font-mono uppercase">Issues</span>
          </div>
          <p className="text-xl font-bold font-mono text-[#111111]">
            {stats.issues_count.toLocaleString()}
          </p>
        </div>

        <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
          <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
            <GitPullRequest className="w-4 h-4" />
            <span className="text-[11px] font-mono uppercase">PRs</span>
          </div>
          <p className="text-xl font-bold font-mono text-[#111111]">
            {stats.prs_count.toLocaleString()}
          </p>
        </div>

        <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
          <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
            <Users className="w-4 h-4" />
            <span className="text-[11px] font-mono uppercase">Contributors</span>
          </div>
          <p className="text-xl font-bold font-mono text-[#111111]">
            {stats.contributors_count.toLocaleString()}
          </p>
        </div>
      </div>

      {/* Two Column Section: Repository Modules & Contributors */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Repository Modules (2 cols) */}
        <div className="lg:col-span-2 bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-[#E8DECF]">
            <h2 className="text-sm font-semibold text-[#111111]">
              Repository Modules & Packages
            </h2>
            <span className="text-xs text-[#6B665F] font-mono">
              {topModules.length} detected modules
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {topModules.length === 0 ? (
              <p className="text-xs text-[#6B665F]">No module packages detected.</p>
            ) : (
              topModules.map((m) => (
                <div
                  key={m.name}
                  onClick={onNavigateToCode}
                  className="p-3 rounded-lg border border-[#E8DECF] bg-[#FAF6EE] hover:bg-[#F5EFE4] transition-colors cursor-pointer flex items-center justify-between"
                >
                  <div>
                    <div className="text-xs font-mono font-bold text-[#111111]">
                      /{m.name}
                    </div>
                    <div className="text-[11px] text-[#6B665F] mt-0.5">
                      {m.count} source files
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    {m.languages.map((lang) => (
                      <span
                        key={lang}
                        className="px-1.5 py-0.5 rounded text-[9px] font-mono uppercase bg-white border border-[#E8DECF] text-[#6B665F]"
                      >
                        {lang}
                      </span>
                    ))}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Top Contributors (1 col) */}
        <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-[#E8DECF]">
            <h2 className="text-sm font-semibold text-[#111111]">
              Top Contributors
            </h2>
            <span className="text-xs text-[#6B665F] font-mono">
              {topContributors.length} active core
            </span>
          </div>

          <div className="space-y-2.5">
            {topContributors.length === 0 ? (
              <p className="text-xs text-[#6B665F]">No contributor history available.</p>
            ) : (
              topContributors.map((c, idx) => (
                <div
                  key={c.name}
                  className="flex items-center justify-between p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF]"
                >
                  <div className="flex items-center space-x-2 min-w-0">
                    <div className="w-6 h-6 rounded-full bg-stone-200 text-[#111111] flex items-center justify-center text-[10px] font-bold shrink-0">
                      {idx + 1}
                    </div>
                    <span className="text-xs font-medium text-[#111111] truncate">
                      {c.name}
                    </span>
                  </div>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white border border-[#E8DECF] text-[#6B665F] shrink-0">
                    {c.count} commits
                  </span>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Recent History Preview */}
      <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
        <div className="flex items-center justify-between mb-4 pb-3 border-b border-[#E8DECF]">
          <div>
            <h2 className="text-sm font-semibold text-[#111111]">
              Recent Repository History
            </h2>
            <p className="text-xs text-[#6B665F]">
              Latest validated commits with connected changes
            </p>
          </div>
          {onNavigateToHistory && (
            <button
              onClick={onNavigateToHistory}
              className="text-xs font-medium text-[#111111] hover:underline flex items-center gap-1"
            >
              <span>View Full Timeline</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <div className="space-y-2">
          {commits.length === 0 ? (
            <p className="text-xs text-[#6B665F]">No indexed history is available yet.</p>
          ) : (
            commits.slice(0, 4).map((c) => (
              <div
                key={c.sha}
                className="p-3 rounded-lg border border-[#E8DECF] bg-[#FAF6EE] flex items-center justify-between gap-3"
              >
                <div className="flex items-center space-x-2.5 min-w-0">
                  <GitCommit className="w-4 h-4 text-[#111111] shrink-0" />
                  <div className="min-w-0">
                    <span className="text-xs font-medium text-[#111111] block truncate">
                      {c.message}
                    </span>
                    <span className="text-[10px] font-mono text-[#6B665F]">
                      {c.sha.slice(0, 7)} by {c.author_name} • {new Date(c.committed_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
