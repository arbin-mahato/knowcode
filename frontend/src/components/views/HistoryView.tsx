"use client";

import React, { useState } from "react";
import {
  ArrowRight,
  GitCommit,
  User,
} from "lucide-react";
import { CodeBlock } from "@/components/common/CodeBlock";
import { CommitItem } from "@/lib/types";

interface HistoryViewProps {
  commits?: CommitItem[];
  onExplainChange?: (commitSha: string, diffText: string) => void;
}

export function HistoryView({
  commits = [],
  onExplainChange,
}: HistoryViewProps) {
  const [selectedCommit, setSelectedCommit] = useState<CommitItem | null>(commits && commits.length > 0 ? commits[0] : null);

  React.useEffect(() => {
    if (commits && commits.length > 0) {
      setSelectedCommit(commits[0]);
    }
  }, [commits]);

  return (
    <div className="max-w-6xl mx-auto px-4 py-8">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-[#111111] tracking-tight">
          Repository History Timeline
        </h1>
        <p className="text-xs text-[#6B665F]">
          Click any commit event to inspect diffs, linked pull requests, and author provenance.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Timeline Events List (Left 5 cols) */}
        <div className="lg:col-span-5 space-y-3">
          {commits.map((c) => {
            const isSelected = selectedCommit?.sha === c.sha;
            return (
              <div
                key={c.sha}
                onClick={() => setSelectedCommit(c)}
                className={`p-4 rounded-xl border transition-all cursor-pointer relative ${
                  isSelected
                    ? "bg-white border-[#111111] shadow-sm ring-1 ring-[#111111]"
                    : "bg-white border-[#E8DECF] hover:border-[#111111]"
                }`}
              >
                <div className="flex items-start justify-between mb-1.5">
                  <div className="flex items-center space-x-2">
                    <span className="w-6 h-6 rounded-full bg-[#F5EFE4] border border-[#E8DECF] flex items-center justify-center shrink-0">
                      <GitCommit className="w-3.5 h-3.5 text-[#111111]" />
                    </span>
                    <span className="text-xs font-mono font-bold text-[#111111]">
                      {c.sha.slice(0, 8)}
                    </span>
                  </div>
                  <span className="text-[10px] font-mono text-[#6B665F]">
                    {new Date(c.committed_at).toLocaleDateString()}
                  </span>
                </div>

                <p className="text-xs font-medium text-[#111111] mb-2 pl-8 line-clamp-2">
                  {c.message}
                </p>

                <div className="flex items-center justify-between pl-8 text-[11px] text-[#6B665F] font-mono border-t border-[#E8DECF] pt-2">
                  <div className="flex items-center space-x-1.5">
                    <User className="w-3 h-3 text-[#6B665F]" />
                    <span>{c.author_name}</span>
                  </div>
                  {c.pr_number && (
                    <span className="text-[10px] text-[#111111] bg-[#F5EFE4] px-1.5 py-0.5 rounded border border-[#E8DECF]">
                      PR #{c.pr_number}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Selected Commit Event Details & Diff (Right 7 cols) */}
        <div className="lg:col-span-7 bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-sm space-y-6">
          {selectedCommit ? (
            <>
              <div className="flex items-start justify-between pb-4 border-b border-[#E8DECF]">
                <div>
                  <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F]">
                    Commit Details & Provenance
                  </span>
                  <h2 className="text-sm font-semibold font-mono text-[#111111] mt-0.5">
                    {selectedCommit.sha}
                  </h2>
                  <p className="text-sm font-medium text-[#111111] mt-1">
                    {selectedCommit.message}
                  </p>
                </div>

                {onExplainChange && selectedCommit.diff && (
                  <button
                    onClick={() =>
                      onExplainChange(selectedCommit.sha, selectedCommit.diff || "")
                    }
                    className="px-3.5 py-1.5 bg-[#111111] hover:bg-black text-white text-xs font-medium rounded-lg transition-colors flex items-center space-x-1.5 shrink-0"
                  >
                    <span>Explain this change</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>

              {/* Metadata Cards */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div className="p-3 bg-[#FAF6EE] rounded-lg border border-[#E8DECF]">
                  <span className="text-[10px] font-mono uppercase text-[#6B665F] block">
                    Author
                  </span>
                  <p className="font-medium text-[#111111] mt-0.5 truncate">
                    {selectedCommit.author_name}
                  </p>
                  <span className="text-[10px] text-[#6B665F] font-mono truncate block">
                    {selectedCommit.author_email || "author@github"}
                  </span>
                </div>

                <div className="p-3 bg-[#FAF6EE] rounded-lg border border-[#E8DECF]">
                  <span className="text-[10px] font-mono uppercase text-[#6B665F] block">
                    Committed Date
                  </span>
                  <p className="font-medium text-[#111111] mt-0.5">
                    {new Date(selectedCommit.committed_at).toLocaleString()}
                  </p>
                </div>

                <div className="p-3 bg-[#FAF6EE] rounded-lg border border-[#E8DECF]">
                  <span className="text-[10px] font-mono uppercase text-[#6B665F] block">
                    Linked PR / Issue
                  </span>
                  <p className="font-medium text-[#111111] mt-0.5">
                    {selectedCommit.pr_number ? `PR #${selectedCommit.pr_number}` : "Direct Commit"}
                  </p>
                  {selectedCommit.issue_number && (
                    <span className="text-[10px] text-[#6B665F]">
                      Fixes #{selectedCommit.issue_number}
                    </span>
                  )}
                </div>
              </div>

              {/* Diff Viewer */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                    Patched Lines / Diff
                  </span>
                  <span className="text-[11px] font-mono text-[#6B665F]">
                    {(selectedCommit.files_changed || []).join(", ") || "No changed-file metadata recorded"}
                  </span>
                </div>

                <CodeBlock
                  code={
                    selectedCommit.diff ||
                    `// No raw patch loaded for ${selectedCommit.sha.slice(0, 8)}.\n// Full tree diff available in backend storage.`
                  }
                  language="diff"
                  filename="diff.patch"
                />
              </div>
            </>
          ) : (
            <div className="py-12 text-center text-xs text-[#6B665F]">
              No commit selected. Select a commit from the timeline to inspect changes.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
