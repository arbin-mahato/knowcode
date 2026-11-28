"use client";

import React, { useEffect, useState } from "react";
import {
  GitCommit,
  GitPullRequest,
  FileCode,
  Search,
  User,
  ArrowLeft,
} from "lucide-react";
import { CommitItem, PullRequestItem } from "@/lib/types";
import { fetchRepositoryCommit, fetchRepositoryPullDiff, fetchRepositoryPulls } from "@/lib/api";

interface DiffViewProps {
  repositoryId?: string;
  commits?: CommitItem[];
  pullRequests?: PullRequestItem[];
  initialPrNumber?: number | null;
  initialSha?: string | null;
  initialMode?: "pull-requests" | "commits";
  onBackToPrs?: () => void;
}

interface FileDiffDetail {
  filename: string;
  status: string;
  additions: number;
  deletions: number;
  patch?: string;
}

interface CommitDetailResponse extends CommitItem {
  files?: FileDiffDetail[];
}

interface PullRequestDetailResponse {
  id?: string;
  number: number;
  title: string;
  body?: string;
  state?: string;
  is_merged?: boolean;
  author_name?: string;
  files?: FileDiffDetail[];
}

export function DiffView({
  repositoryId,
  commits = [],
  pullRequests: initialPrs = [],
  initialPrNumber = null,
  initialSha = null,
  initialMode,
  onBackToPrs,
}: DiffViewProps) {
  // Mode: "pull-requests" or "commits"
  const [mode, setMode] = useState<"pull-requests" | "commits">(() => {
    if (initialPrNumber) return "pull-requests";
    if (initialSha) return "commits";
    if (initialMode) return initialMode;
    if (initialPrs.length > 0) return "pull-requests";
    return "commits";
  });

  // PRs state
  const [prs, setPrs] = useState<PullRequestItem[]>(initialPrs);
  const [selectedPrNumber, setSelectedPrNumber] = useState<number | null>(initialPrNumber);
  const [prDetail, setPrDetail] = useState<PullRequestDetailResponse | null>(null);
  const [prLoading, setPrLoading] = useState<boolean>(false);
  const [selectedPrFilename, setSelectedPrFilename] = useState<string | null>(null);

  // Commits state
  const [selectedSha, setSelectedSha] = useState<string | null>(initialSha);
  const [commitDetail, setCommitDetail] = useState<CommitDetailResponse | null>(null);
  const [commitLoading, setCommitLoading] = useState<boolean>(false);
  const [selectedCommitFilename, setSelectedCommitFilename] = useState<string | null>(null);

  // Search filter
  const [searchQuery, setSearchQuery] = useState<string>("");

  // Sync PRs prop
  useEffect(() => {
    if (initialPrs.length > 0) {
      setPrs(initialPrs);
    } else if (repositoryId && prs.length === 0) {
      fetchRepositoryPulls(repositoryId, 1, 100)
        .then((fetched) => {
          if (Array.isArray(fetched)) setPrs(fetched);
        })
        .catch((err) => console.error("Failed to load PRs for DiffView:", err));
    }
  }, [initialPrs, repositoryId]);

  // If initialPrNumber is passed or changed, switch mode to pull-requests
  useEffect(() => {
    if (initialPrNumber) {
      setMode("pull-requests");
      setSelectedPrNumber(initialPrNumber);
    }
  }, [initialPrNumber]);

  // Default selection for PRs
  useEffect(() => {
    if (mode === "pull-requests" && prs.length > 0 && !selectedPrNumber) {
      setSelectedPrNumber(prs[0].number);
    }
  }, [mode, prs, selectedPrNumber]);

  // Default selection for Commits
  useEffect(() => {
    if (mode === "commits" && commits.length > 0 && !selectedSha) {
      setSelectedSha(commits[0].sha);
    }
  }, [mode, commits, selectedSha]);

  // Fetch PR Diff Details
  useEffect(() => {
    if (!repositoryId || !selectedPrNumber || mode !== "pull-requests") return;

    let mounted = true;
    setPrLoading(true);

    fetchRepositoryPullDiff(repositoryId, selectedPrNumber)
      .then((res: PullRequestDetailResponse) => {
        if (!mounted) return;
        setPrDetail(res);
        if (res.files && res.files.length > 0) {
          setSelectedPrFilename(res.files[0].filename);
        } else {
          setSelectedPrFilename(null);
        }
      })
      .catch((err) => {
        if (!mounted) return;
        console.error("Failed to fetch PR diff details:", err);
      })
      .finally(() => {
        if (mounted) setPrLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [repositoryId, selectedPrNumber, mode]);

  // Fetch Commit Diff Details
  useEffect(() => {
    if (!repositoryId || !selectedSha || mode !== "commits") return;

    let mounted = true;
    setCommitLoading(true);

    fetchRepositoryCommit(repositoryId, selectedSha)
      .then((res: CommitDetailResponse) => {
        if (!mounted) return;
        setCommitDetail(res);
        if (res.files && res.files.length > 0) {
          setSelectedCommitFilename(res.files[0].filename);
        } else {
          setSelectedCommitFilename(null);
        }
      })
      .catch((err) => {
        if (!mounted) return;
        console.error("Failed to fetch commit details:", err);
      })
      .finally(() => {
        if (mounted) setCommitLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [repositoryId, selectedSha, mode]);

  // Filtered PRs
  const filteredPrs = prs.filter((p) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      p.number.toString().includes(q) ||
      p.title.toLowerCase().includes(q) ||
      (p.author_name && p.author_name.toLowerCase().includes(q))
    );
  });

  // Filtered Commits
  const filteredCommits = commits.filter((c) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      c.sha.toLowerCase().includes(q) ||
      c.message.toLowerCase().includes(q) ||
      (c.author_name && c.author_name.toLowerCase().includes(q))
    );
  });

  // Current active files and active file depending on mode
  const activeFiles = mode === "pull-requests" ? prDetail?.files : commitDetail?.files;
  const activeSelectedFilename = mode === "pull-requests" ? selectedPrFilename : selectedCommitFilename;
  const activeFile = activeFiles?.find((f) => f.filename === activeSelectedFilename);
  const isLoading = mode === "pull-requests" ? prLoading : commitLoading;

  // Selected item metadata
  const currentPr = prs.find((p) => p.number === selectedPrNumber);
  const currentCommit = commits.find((c) => c.sha === selectedSha);

  const totalAdditions = activeFiles?.reduce((sum, f) => sum + (f.additions || 0), 0) ?? 0;
  const totalDeletions = activeFiles?.reduce((sum, f) => sum + (f.deletions || 0), 0) ?? 0;

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col bg-[#F5EFE4] overflow-hidden">
      {/* Top Header */}
      <div className="border-b border-[#DDD5C7] bg-[#ECE5D8]/90 backdrop-blur px-6 py-3 flex items-center justify-between gap-4 shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          {onBackToPrs && (
            <button
              onClick={onBackToPrs}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border border-[#DDD5C7] bg-[#F5EFE4] hover:bg-white text-xs font-medium text-[#111111] transition-colors cursor-pointer"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Pull Requests</span>
            </button>
          )}

          <div className="flex items-center gap-2">
            {mode === "pull-requests" ? (
              <GitPullRequest className="w-5 h-5 text-[#111111]" />
            ) : (
              <GitCommit className="w-5 h-5 text-[#111111]" />
            )}
            <h1 className="text-base font-serif font-bold text-[#111111] tracking-tight">
              Diff Inspector
            </h1>
          </div>

          {/* Mode Switcher Tabs */}
          <div className="inline-flex items-center bg-[#DDD5C7]/70 p-0.5 rounded-lg text-xs font-mono">
            <button
              onClick={() => {
                setMode("pull-requests");
                setSearchQuery("");
              }}
              className={`px-3 py-1 rounded-md transition-all flex items-center gap-1.5 ${
                mode === "pull-requests"
                  ? "bg-[#111111] text-white shadow-2xs font-semibold"
                  : "text-[#6B665F] hover:text-[#111111]"
              }`}
            >
              <GitPullRequest className="w-3.5 h-3.5" />
              <span>Pull Requests ({prs.length})</span>
            </button>
            <button
              onClick={() => {
                setMode("commits");
                setSearchQuery("");
              }}
              className={`px-3 py-1 rounded-md transition-all flex items-center gap-1.5 ${
                mode === "commits"
                  ? "bg-[#111111] text-white shadow-2xs font-semibold"
                  : "text-[#6B665F] hover:text-[#111111]"
              }`}
            >
              <GitCommit className="w-3.5 h-3.5" />
              <span>Commits ({commits.length})</span>
            </button>
          </div>
        </div>

        {/* Selected target summary badge */}
        <div className="hidden lg:flex items-center gap-3 text-xs font-mono">
          {mode === "pull-requests" && currentPr && (
            <div className="flex items-center gap-2 bg-[#F5EFE4] px-3 py-1 rounded-lg border border-[#DDD5C7]">
              <span className="font-bold text-[#111111]">PR #{currentPr.number}</span>
              <span className="text-[#6B665F] truncate max-w-xs">{currentPr.title}</span>
              {currentPr.is_merged || String(currentPr.state).toLowerCase() === "merged" ? (
                <span className="px-1.5 py-0.2 rounded text-[10px] bg-purple-100 text-purple-800 uppercase font-semibold">
                  Merged
                </span>
              ) : (
                <span className="px-1.5 py-0.2 rounded text-[10px] bg-emerald-100 text-emerald-800 uppercase font-semibold">
                  {currentPr.state || "Open"}
                </span>
              )}
            </div>
          )}

          {mode === "commits" && currentCommit && (
            <div className="flex items-center gap-2 bg-[#F5EFE4] px-3 py-1 rounded-lg border border-[#DDD5C7]">
              <span className="font-bold text-[#111111]">{currentCommit.sha.slice(0, 7)}</span>
              <span className="text-[#6B665F] truncate max-w-xs">{currentCommit.message}</span>
            </div>
          )}

          {activeFiles && activeFiles.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-emerald-700 font-bold">+{totalAdditions}</span>
              <span className="text-rose-700 font-bold">-{totalDeletions}</span>
            </div>
          )}
        </div>
      </div>

      {/* Main 3-Column Layout: Items List | Changed Files | Diff Patch */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Column: Item Selector (PRs or Commits) */}
        <div className="w-80 border-r border-[#DDD5C7] flex flex-col bg-[#F5EFE4] shrink-0">
          <div className="p-3 border-b border-[#DDD5C7] bg-[#ECE5D8]/50">
            <div className="relative">
              <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-[#6B665F]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={
                  mode === "pull-requests"
                    ? "Filter by PR #, title, or author..."
                    : "Filter by SHA or message..."
                }
                className="w-full pl-8 pr-3 py-1.5 rounded-lg text-xs bg-white border border-[#DDD5C7] text-[#111111] placeholder-[#6B665F]/60 focus:outline-none focus:border-[#111111]"
              />
            </div>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-[#DDD5C7]/50">
            {mode === "pull-requests" ? (
              filteredPrs.length > 0 ? (
                filteredPrs.map((pr) => {
                  const isSelected = pr.number === selectedPrNumber;
                  const isMerged = pr.is_merged || String(pr.state).toLowerCase() === "merged";
                  return (
                    <div
                      key={pr.number}
                      onClick={() => setSelectedPrNumber(pr.number)}
                      className={`p-3 cursor-pointer transition-colors ${
                        isSelected
                          ? "bg-[#ECE5D8] border-l-2 border-l-[#111111]"
                          : "hover:bg-[#ECE5D8]/50"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1 text-[11px] font-mono text-[#6B665F] mb-1">
                        <span className="font-bold text-[#111111]">#{pr.number}</span>
                        {isMerged ? (
                          <span className="px-1.5 py-0.2 rounded text-[9px] bg-purple-100 text-purple-800 uppercase font-semibold">
                            Merged
                          </span>
                        ) : (
                          <span className="px-1.5 py-0.2 rounded text-[9px] bg-emerald-100 text-emerald-800 uppercase font-semibold">
                            {pr.state || "Open"}
                          </span>
                        )}
                      </div>
                      <div className="text-xs font-medium text-[#111111] line-clamp-2 leading-relaxed">
                        {pr.title}
                      </div>
                      <div className="mt-1.5 text-[11px] text-[#6B665F] flex items-center justify-between">
                        <div className="flex items-center gap-1">
                          <User className="w-3 h-3" />
                          <span className="truncate max-w-[120px]">{pr.author_name || "contributor"}</span>
                        </div>
                        <span>{new Date(pr.created_at).toLocaleDateString()}</span>
                      </div>
                    </div>
                  );
                })
              ) : (
                <div className="p-6 text-center text-xs text-[#6B665F]">
                  No pull requests matching filter.
                </div>
              )
            ) : filteredCommits.length > 0 ? (
              filteredCommits.map((c) => {
                const isSelected = c.sha === selectedSha;
                return (
                  <div
                    key={c.sha}
                    onClick={() => setSelectedSha(c.sha)}
                    className={`p-3 cursor-pointer transition-colors ${
                      isSelected
                        ? "bg-[#ECE5D8] border-l-2 border-l-[#111111]"
                        : "hover:bg-[#ECE5D8]/50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1 text-[11px] font-mono text-[#6B665F] mb-1">
                      <span className="font-bold text-[#111111]">{c.sha.slice(0, 7)}</span>
                      <span>{new Date(c.committed_at).toLocaleDateString()}</span>
                    </div>
                    <div className="text-xs font-medium text-[#111111] line-clamp-2 leading-relaxed">
                      {c.message}
                    </div>
                    <div className="mt-1.5 text-[11px] text-[#6B665F] flex items-center gap-1">
                      <User className="w-3 h-3" />
                      <span className="truncate">{c.author_name}</span>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="p-6 text-center text-xs text-[#6B665F]">
                No commits matching filter.
              </div>
            )}
          </div>
        </div>

        {/* Middle Column: Changed Files List */}
        <div className="w-72 border-r border-[#DDD5C7] flex flex-col bg-[#ECE5D8]/30 shrink-0">
          <div className="p-3 border-b border-[#DDD5C7] bg-[#ECE5D8]/60 flex items-center justify-between">
            <div>
              <div className="text-xs font-mono font-bold text-[#111111]">
                CHANGED FILES
              </div>
              <div className="text-[11px] text-[#6B665F]">
                {isLoading
                  ? "Loading diff..."
                  : activeFiles
                  ? `${activeFiles.length} file${activeFiles.length === 1 ? "" : "s"} modified`
                  : "0 files"}
              </div>
            </div>

            {activeFiles && activeFiles.length > 0 && (
              <div className="text-[10px] font-mono text-right">
                <span className="text-emerald-700 font-bold">+{totalAdditions}</span>{" "}
                <span className="text-rose-700 font-bold">-{totalDeletions}</span>
              </div>
            )}
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-[#DDD5C7]/50">
            {isLoading ? (
              <div className="p-6 text-center text-xs text-[#6B665F] font-mono">
                Fetching file patches...
              </div>
            ) : activeFiles && activeFiles.length > 0 ? (
              activeFiles.map((f) => {
                const isSelected = f.filename === activeSelectedFilename;
                return (
                  <div
                    key={f.filename}
                    onClick={() => {
                      if (mode === "pull-requests") {
                        setSelectedPrFilename(f.filename);
                      } else {
                        setSelectedCommitFilename(f.filename);
                      }
                    }}
                    className={`p-3 cursor-pointer transition-colors ${
                      isSelected
                        ? "bg-[#ECE5D8] border-l-2 border-l-[#111111]"
                        : "hover:bg-[#ECE5D8]/50"
                    }`}
                  >
                    <div className="flex items-center gap-1.5 min-w-0">
                      <FileCode className="w-3.5 h-3.5 text-[#6B665F] shrink-0" />
                      <span className="text-xs font-mono text-[#111111] truncate font-medium">
                        {f.filename}
                      </span>
                    </div>
                    <div className="mt-1.5 flex items-center justify-between text-[10px] font-mono">
                      <span className="uppercase text-[#6B665F]">{f.status || "modified"}</span>
                      <div className="flex items-center gap-2">
                        {f.additions > 0 && (
                          <span className="text-emerald-700 font-bold">+{f.additions}</span>
                        )}
                        {f.deletions > 0 && (
                          <span className="text-rose-700 font-bold">-{f.deletions}</span>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="p-6 text-center text-xs text-[#6B665F]">
                {mode === "pull-requests"
                  ? "No file diffs recorded for this PR yet."
                  : "No file patch details recorded for this commit."}
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Line-by-Line Patch Diff Viewer */}
        <div className="flex-1 flex flex-col overflow-hidden bg-white">
          {activeFile ? (
            <div className="flex-1 flex flex-col overflow-hidden">
              {/* Diff Header */}
              <div className="px-6 py-3 border-b border-[#DDD5C7] bg-[#ECE5D8]/40 flex items-center justify-between shrink-0">
                <div className="flex items-center gap-2 min-w-0">
                  <FileCode className="w-4 h-4 text-[#111111] shrink-0" />
                  <span className="text-xs font-mono font-bold text-[#111111] truncate">
                    {activeFile.filename}
                  </span>
                  <span className="text-[10px] font-mono uppercase px-1.5 py-0.5 rounded bg-white border border-[#DDD5C7] text-[#6B665F]">
                    {activeFile.status || "modified"}
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs font-mono">
                  {activeFile.additions > 0 && (
                    <span className="text-emerald-700 font-bold">+{activeFile.additions}</span>
                  )}
                  {activeFile.deletions > 0 && (
                    <span className="text-rose-700 font-bold">-{activeFile.deletions}</span>
                  )}
                </div>
              </div>

              {/* Patch Content */}
              <div className="flex-1 overflow-auto p-4 font-mono text-xs leading-5 bg-[#FAF8F5]">
                {activeFile.patch ? (
                  activeFile.patch.split("\n").map((line, idx) => {
                    const isAddition = line.startsWith("+") && !line.startsWith("+++");
                    const isDeletion = line.startsWith("-") && !line.startsWith("---");
                    const isHunkHeader = line.startsWith("@@");

                    let lineStyle = "text-[#111111]";
                    let bgStyle = "bg-transparent";

                    if (isAddition) {
                      lineStyle = "text-emerald-900";
                      bgStyle = "bg-emerald-50";
                    } else if (isDeletion) {
                      lineStyle = "text-rose-900";
                      bgStyle = "bg-rose-50";
                    } else if (isHunkHeader) {
                      lineStyle = "text-blue-800 font-bold";
                      bgStyle = "bg-blue-50/50";
                    }

                    return (
                      <div
                        key={idx}
                        className={`flex items-start px-2 py-0.5 rounded-sm ${bgStyle} ${lineStyle}`}
                      >
                        <span className="w-8 select-none text-[10px] text-stone-400 text-right pr-3 shrink-0">
                          {idx + 1}
                        </span>
                        <pre className="whitespace-pre-wrap break-all flex-1 font-mono">
                          {line || " "}
                        </pre>
                      </div>
                    );
                  })
                ) : (
                  <div className="p-8 text-center text-[#6B665F]">
                    <p className="text-sm font-semibold text-[#111111]">Binary or No Patch Available</p>
                    <p className="mt-1 text-xs">
                      The patch contents for this file were not stored or are in binary format.
                    </p>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center p-8 bg-[#F5EFE4]/30">
              <div className="text-center max-w-sm">
                <FileCode className="w-8 h-8 mx-auto mb-2 text-[#6B665F]" />
                <h3 className="text-sm font-semibold text-[#111111]">Select a File to View Diff</h3>
                <p className="text-xs text-[#6B665F] mt-1">
                  Choose any modified file from the list to inspect its line-by-line git additions and deletions.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
