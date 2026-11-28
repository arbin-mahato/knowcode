"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Code2,
  GitPullRequest,
  History,
  Layers,
  Loader2,
  Search,
  Sparkles,
  Wrench,
  X,
} from "lucide-react";
import { Header } from "@/components/layout/Header";
import { Sidebar } from "@/components/layout/Sidebar";
import { AiInvestigatorView } from "@/components/views/AiInvestigatorView";
import { CodeExplorerView } from "@/components/views/CodeExplorerView";
import { ContributorView } from "@/components/views/ContributorView";
import { DiffView } from "@/components/views/DiffView";
import { HistoryView } from "@/components/views/HistoryView";
import { IssuesView } from "@/components/views/IssuesView";
import { LandingView } from "@/components/views/LandingView";
import { MaintainerView } from "@/components/views/MaintainerView";
import { ProvenanceGraphView } from "@/components/views/ProvenanceGraphView";
import { PullRequestsView } from "@/components/views/PullRequestsView";
import { RepositoryView } from "@/components/views/RepositoryView";
import { SettingsView } from "@/components/views/SettingsView";
import { useKeyboardShortcuts } from "@/hooks/useKeyboardShortcuts";
import {
  createRepository,
  fetchRepositories,
  fetchRepositoryCommits,
  fetchRepositoryFiles,
  fetchRepositoryIssues,
  fetchRepositoryPulls,
  fetchRepositoryStatus,
  fetchRepositorySymbols,
} from "@/lib/api";
import {
  CommitItem,
  FileItem,
  IssueItem,
  NavigationTab,
  PullRequestItem,
  RepositorySummary,
  SymbolItem,
} from "@/lib/types";

export default function Home() {
  const [activeTab, setActiveTab] = useState<NavigationTab>("overview");
  const [repository, setRepository] = useState<RepositorySummary | null>(null);
  const [isDemoMode, setIsDemoMode] = useState<boolean>(false);
  const [isSearchOpen, setIsSearchOpen] = useState<boolean>(false);
  const [searchQuery, setSearchQuery] = useState<string>("");

  // Live repository datasets
  const [files, setFiles] = useState<FileItem[]>([]);
  const [symbols, setSymbols] = useState<SymbolItem[]>([]);
  const [commits, setCommits] = useState<CommitItem[]>([]);
  const [issues, setIssues] = useState<IssueItem[]>([]);
  const [pullRequests, setPullRequests] = useState<PullRequestItem[]>([]);

  // Ingestion status tracking
  const [isIndexing, setIsIndexing] = useState<boolean>(false);
  const [indexingProgress, setIndexingProgress] = useState<number>(0);
  const [indexingStep, setIndexingStep] = useState<string>("");

  const [investigationContext, setInvestigationContext] = useState<{
    question?: string;
    symbolName?: string;
  }>({
    question: "",
    symbolName: "",
  });
  const [selectedDiffPrNumber, setSelectedDiffPrNumber] = useState<number | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Global keyboard shortcuts (Cmd+K, Esc, 1-9)
  useKeyboardShortcuts({
    onOpenSearch: () => setIsSearchOpen(true),
    onCloseModals: () => {
      setIsSearchOpen(false);
      setMobileMenuOpen(false);
    },
    onSelectTab: (tab) => setActiveTab(tab),
    isModalOpen: isSearchOpen || mobileMenuOpen,
  });

  // Pre-load existing indexed repository from backend if available
  useEffect(() => {
    async function initRepos() {
      try {
        const repos = await fetchRepositories();
        if (repos && repos.length > 0) {
          const first = repos[0];
          if (first) {
            await loadRepositoryData(first);
          }
        }
      } catch {
        // keep mock default
      }
    }
    initRepos();
  }, []);

  const loadRepositoryData = async (repo: RepositorySummary) => {
    try {
      const [statusData, repoFiles, repoSymbols, repoCommits, repoIssues, repoPulls] =
        await Promise.all([
          fetchRepositoryStatus(repo.id),
          fetchRepositoryFiles(repo.id, 1, 150),
          fetchRepositorySymbols(repo.id, 1, 100),
          fetchRepositoryCommits(repo.id, 1, 50),
          fetchRepositoryIssues(repo.id, 1, 500),
          fetchRepositoryPulls(repo.id, 1, 500),
        ]);

      setFiles(repoFiles);
      setSymbols(repoSymbols);
      setCommits(repoCommits);
      setIssues(repoIssues);
      setPullRequests(repoPulls);

      // Extract unique commit authors and combine with statusData
      const uniqueCommitAuthors = new Set(repoCommits.map((c) => c.author_name).filter(Boolean));
      const contributorsCount = statusData?.contributors_count || uniqueCommitAuthors.size || 1;

      const updatedRepo: RepositorySummary = {
        ...repo,
        status: statusData?.status || repo.status,
        stats: {
          files_count: statusData?.files_count ?? repoFiles.length,
          symbols_count: statusData?.symbols_count ?? repoSymbols.length,
          commits_count: statusData?.commits_count ?? repoCommits.length,
          issues_count: statusData?.issues_count ?? repoIssues.length,
          open_issues_count: statusData?.open_issues_count,
          closed_issues_count: statusData?.closed_issues_count,
          prs_count: statusData?.pull_requests_count ?? repoPulls.length,
          open_prs_count: statusData?.open_pull_requests_count,
          merged_prs_count: statusData?.merged_pull_requests_count,
          contributors_count: contributorsCount,
        },
      };

      setRepository(updatedRepo);
      setIsDemoMode(false);
      return { files: repoFiles, symbols: repoSymbols };
    } catch {
      setFiles([]);
      setSymbols([]);
      setCommits([]);
      setIssues([]);
      setPullRequests([]);
      return { files: [], symbols: [] };
    }
  };

  const waitForIndexing = async (repoId: string): Promise<void> => {
    setIsIndexing(true);
    let attempts = 0;
    const maxAttempts = 40;

    while (attempts < maxAttempts) {
      attempts++;
      const statusData = await fetchRepositoryStatus(repoId);
      if (statusData) {
        setIndexingProgress(statusData.active_job?.progress_pct ?? 0);
        setIndexingStep(statusData.active_job?.current_step ?? "Processing repository...");

        if (statusData.status === "READY" || statusData.status === "ready") {
          setIsIndexing(false);
          return;
        }
        if (statusData.status === "FAILED" || statusData.status === "failed") {
          setIsIndexing(false);
          return;
        }
      }
      await new Promise((r) => setTimeout(r, 1500));
    }
    setIsIndexing(false);
  };

  const handleStartInvestigation = async (url: string, question: string) => {
    setIsDemoMode(false);
    try {
      const repo = await createRepository(url);
      setRepository(repo);

      if (String(repo.status).toLowerCase() !== "ready") {
        await waitForIndexing(repo.id);
      }

      const { symbols: loadedSymbols } = await loadRepositoryData(repo);

      // Extract symbol name from question or match with symbols list
      let foundSymbol: string | undefined;
      const parenMatch = question.match(/([a-zA-Z0-9_]+)\s*\(\)/);
      if (parenMatch) {
        foundSymbol = parenMatch[1];
      } else if (loadedSymbols && loadedSymbols.length > 0) {
        const match = loadedSymbols.find((s) =>
          question.toLowerCase().includes(s.name.toLowerCase())
        );
        if (match) foundSymbol = match.name;
      }

      setInvestigationContext({
        question,
        symbolName: foundSymbol || (loadedSymbols && loadedSymbols.length > 0 ? loadedSymbols[0].name : undefined),
      });

      setActiveTab("investigator");
    } catch (e) {
      console.error("Failed to start investigation:", e);
      setActiveTab("investigator");
    }
  };

  const handleExploreRepository = async (url: string) => {
    setIsDemoMode(false);
    try {
      const repo = await createRepository(url);
      setRepository(repo);

      if (String(repo.status).toLowerCase() !== "ready") {
        await waitForIndexing(repo.id);
      }

      await loadRepositoryData(repo);
      setActiveTab("code");
    } catch (e) {
      console.error("Failed to explore repository:", e);
      setActiveTab("code");
    }
  };

  const handleInvestigateSymbol = (symbolName: string) => {
    setInvestigationContext({
      question: `Why does ${symbolName}() exist?`,
      symbolName,
    });
    setActiveTab("investigator");
  };

  const handleExplainDiff = (title: string) => {
    setInvestigationContext({
      question: title,
      symbolName: symbols.length > 0 ? symbols[0].name : undefined,
    });
    setActiveTab("investigator");
  };

  const repositoryLabel = repository ? `${repository.owner}/${repository.name}` : "No repository selected";

  const QUICK_COMMANDS = [
    {
      label: symbols[0] ? `Ask: Why does ${symbols[0].name}() exist?` : "Ask about indexed code",
      tab: "investigator" as NavigationTab,
      action: () =>
        handleStartInvestigation(
          repository?.url || "",
          `Why does ${symbols[0]?.name || "this code"} exist?`
        ),
      icon: Sparkles,
    },
    {
      label: "Contributor Copilot (Issue #241 Plan)",
      tab: "contributor" as NavigationTab,
      action: () => setActiveTab("contributor"),
      icon: Wrench,
    },
    {
      label: "Maintainer Copilot (Review Brief & Proposal)",
      tab: "maintainer" as NavigationTab,
      action: () => setActiveTab("maintainer"),
      icon: GitPullRequest,
    },
    {
      label: "Open Provenance Knowledge Graph",
      tab: "provenance" as NavigationTab,
      action: () => setActiveTab("provenance"),
      icon: Layers,
    },
    {
      label: "Explore Code Symbols & AST",
      tab: "code" as NavigationTab,
      action: () => setActiveTab("code"),
      icon: Code2,
    },
    {
      label: "Browse Lineage History & Commits",
      tab: "history" as NavigationTab,
      action: () => setActiveTab("history"),
      icon: History,
    },
  ];

  const filteredCommands = searchQuery.trim()
    ? QUICK_COMMANDS.filter((cmd) =>
        cmd.label.toLowerCase().includes(searchQuery.toLowerCase())
      )
    : QUICK_COMMANDS;

  return (
    <div className="flex h-screen overflow-hidden bg-[#F5EFE4] text-[#111111]">
      {/* Desktop Sidebar */}
      <div className="hidden md:flex shrink-0">
        <Sidebar
          activeTab={activeTab}
          onSelectTab={setActiveTab}
          repositoryName={repositoryLabel}
        />
      </div>

      {/* Mobile Drawer Sidebar */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/40 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div className="relative z-50 flex">
            <Sidebar
              activeTab={activeTab}
              onSelectTab={(t) => {
                setActiveTab(t);
                setMobileMenuOpen(false);
              }}
              repositoryName={repositoryLabel}
            />
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <Header
          onToggleMobileMenu={() => setMobileMenuOpen(true)}
          onOpenInvestigator={() => setActiveTab("investigator")}
          onOpenSearch={() => setIsSearchOpen(true)}
          repositoryName={repositoryLabel}
          status={repository?.status || "not_indexed"}
          isDemoMode={isDemoMode}
          activeTab={activeTab}
        />

        {/* Real Ingestion Progress Banner */}
        {isIndexing && (
          <div className="bg-[#111111] text-white px-4 py-2.5 flex items-center justify-between text-xs font-mono shadow-md animate-pulse">
            <div className="flex items-center space-x-2.5">
              <Loader2 className="w-3.5 h-3.5 animate-spin text-[#FAF6EE]" />
              <span>
                Indexing {repositoryLabel}: {indexingStep || "Analyzing AST and Git commits..."}
              </span>
            </div>
            <div className="flex items-center space-x-2">
              <div className="w-24 bg-white/20 rounded-full h-1.5 overflow-hidden">
                <div
                  className="bg-white h-full transition-all duration-300"
                  style={{ width: `${indexingProgress}%` }}
                />
              </div>
              <span className="text-[10px]">{indexingProgress}%</span>
            </div>
          </div>
        )}

        <main className="flex-1 overflow-y-auto">
          {activeTab === "overview" && (
            <LandingView
              onStartInvestigation={handleStartInvestigation}
              onExploreRepository={handleExploreRepository}
              onLaunchDemo={undefined}
            />
          )}

          {activeTab === "repository" && repository && (
            <RepositoryView
              repository={repository}
              files={files}
              commits={commits}
              onNavigateToCode={() => setActiveTab("code")}
              onNavigateToHistory={() => setActiveTab("history")}
              onNavigateToInvestigator={() => setActiveTab("investigator")}
            />
          )}

          {activeTab === "code" && (
            <CodeExplorerView
              repositoryId={repository?.id}
              files={files}
              symbols={symbols}
              onInvestigateSymbol={handleInvestigateSymbol}
            />
          )}

          {activeTab === "history" && (
            <HistoryView
              commits={commits}
              onExplainChange={handleExplainDiff}
            />
          )}

          {activeTab === "issues" && (
            <IssuesView
              issues={issues}
              totalStats={{
                total: repository?.stats?.issues_count,
                open: repository?.stats?.open_issues_count,
                closed: repository?.stats?.closed_issues_count,
              }}
              onInvestigateIssue={(num, title) => {
                setInvestigationContext({
                  question: `Explain issue #${num}: ${title}`,
                });
                setActiveTab("investigator");
              }}
            />
          )}

          {activeTab === "pull-requests" && (
            <PullRequestsView
              repositoryId={repository?.id}
              prs={pullRequests}
              totalStats={{
                total: repository?.stats?.prs_count,
                open: repository?.stats?.open_prs_count,
                merged: repository?.stats?.merged_prs_count,
              }}
              onViewDiff={(prNumber) => {
                setSelectedDiffPrNumber(prNumber || null);
                setActiveTab("diff");
              }}
            />
          )}

          {activeTab === "investigator" && repository && (
            <AiInvestigatorView
              repositoryId={repository.id}
              repositoryName={repositoryLabel}
              symbols={symbols}
              initialQuestion={investigationContext.question}
              initialSymbol={investigationContext.symbolName}
              onNavigateToContributor={() => setActiveTab("contributor")}
            />
          )}

          {activeTab === "diff" && (
            <DiffView
              repositoryId={repository?.id}
              commits={commits}
              pullRequests={pullRequests}
              initialPrNumber={selectedDiffPrNumber}
              onBackToPrs={() => setActiveTab("pull-requests")}
            />
          )}

          {activeTab === "provenance" && (
            <ProvenanceGraphView repositoryId={repository?.id} />
          )}

          {activeTab === "contributor" && repository && (
            <ContributorView
              repositoryId={repository.id}
              issueNumbers={issues.map((issue) => issue.number)}
              symbolNames={symbols.map((symbol) => symbol.name)}
            />
          )}

          {activeTab === "maintainer" && repository && (
            <MaintainerView
              repositoryId={repository.id}
              prNumbers={pullRequests.map((pullRequest) => pullRequest.number)}
            />
          )}

          {activeTab === "settings" && <SettingsView />}
        </main>
      </div>

      {/* Global Quick Search Modal (Cmd+K) */}
      {isSearchOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center pt-20 px-4">
          <div
            className="fixed inset-0 bg-black/40 backdrop-blur-xs transition-opacity"
            onClick={() => setIsSearchOpen(false)}
          />
          <div className="relative bg-white border border-[#E8DECF] rounded-2xl shadow-xl w-full max-w-lg overflow-hidden z-10 animate-in fade-in zoom-in-95 duration-100">
            <div className="flex items-center px-4 py-3 border-b border-[#E8DECF]">
              <Search className="w-4 h-4 text-[#6B665F] mr-2 shrink-0" />
              <input
                type="text"
                autoFocus
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search commands, symbols, views..."
                className="w-full bg-transparent border-none outline-none text-sm text-[#111111] placeholder:text-[#6B665F]"
              />
              <button
                onClick={() => setIsSearchOpen(false)}
                className="p-1 text-[#6B665F] hover:text-[#111111] rounded cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="max-h-72 overflow-y-auto p-2 space-y-1">
              {filteredCommands.length > 0 ? (
                filteredCommands.map((cmd, idx) => {
                  const Icon = cmd.icon;
                  return (
                    <button
                      key={idx}
                      onClick={() => {
                        cmd.action();
                        setIsSearchOpen(false);
                      }}
                      className="w-full flex items-center justify-between p-2.5 rounded-xl hover:bg-[#FAF6EE] text-left text-xs transition-colors cursor-pointer group"
                    >
                      <div className="flex items-center space-x-2.5">
                        <Icon className="w-3.5 h-3.5 text-[#6B665F] group-hover:text-[#111111]" />
                        <span className="font-medium text-[#111111]">{cmd.label}</span>
                      </div>
                      <ArrowRight className="w-3.5 h-3.5 text-[#6B665F] opacity-0 group-hover:opacity-100 transition-opacity" />
                    </button>
                  );
                })
              ) : (
                <div className="p-4 text-center text-xs text-[#6B665F]">
                  No matching commands or symbols found.
                </div>
              )}
            </div>

            <div className="px-4 py-2 bg-[#FAF6EE] border-t border-[#E8DECF] flex items-center justify-between text-[11px] font-mono text-[#6B665F]">
              <span>Navigation: 1-9 tabs</span>
              <span>Close: Esc</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
