"use client";

import React, { useEffect, useMemo, useState } from "react";
import { CheckCircle2, ChevronLeft, ChevronRight, GitPullRequest, Loader2, Search } from "lucide-react";
import { PullRequestItem } from "@/lib/types";
import { fetchRepositoryPulls } from "@/lib/api";

interface PullRequestsViewProps {
  repositoryId?: string;
  prs?: PullRequestItem[];
  totalStats?: {
    total?: number;
    open?: number;
    merged?: number;
  };
  onViewDiff?: (prNumber: number) => void;
}

export function PullRequestsView({
  repositoryId,
  prs = [],
  totalStats,
  onViewDiff,
}: PullRequestsViewProps) {
  const [filter, setFilter] = useState<"all" | "merged" | "open">("all");
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<PullRequestItem[]>(prs);
  const [loading, setLoading] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 10;

  useEffect(() => {
    if (prs && prs.length > 0) {
      setItems(prs);
    }
  }, [prs]);

  useEffect(() => {
    if (!repositoryId) return;

    let mounted = true;
    if (!prs || prs.length === 0) {
      setLoading(true);
    }

    fetchRepositoryPulls(repositoryId, 1, 500)
      .then((data) => {
        if (!mounted) return;
        if (data && data.length > 0) {
          setItems(data);
        }
      })
      .catch((err) => {
        console.error("Failed to load pull requests:", err);
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [repositoryId, prs]);

  // Derived counts
  const totalCount = totalStats?.total && totalStats.total > items.length ? totalStats.total : items.length;
  const mergedCount = useMemo(() => {
    if (totalStats?.merged !== undefined && totalStats.merged > 0 && totalCount > items.length) {
      return totalStats.merged;
    }
    return items.filter((p) => p.is_merged || p.state?.toLowerCase() === "merged").length;
  }, [items, totalStats, totalCount]);
  const openCount = useMemo(() => {
    if (totalStats?.open !== undefined && totalStats.open > 0 && totalCount > items.length) {
      return totalStats.open;
    }
    return items.filter((p) => !p.is_merged && p.state?.toLowerCase() === "open").length;
  }, [items, totalStats, totalCount]);

  const filtered = useMemo(() => {
    return items.filter((p) => {
      const isMerged = p.is_merged || p.state?.toLowerCase() === "merged";
      const isOpen = !isMerged && p.state?.toLowerCase() === "open";
      const matchesFilter =
        filter === "all" ||
        (filter === "merged" && isMerged) ||
        (filter === "open" && isOpen);
      const matchesSearch =
        p.title.toLowerCase().includes(search.toLowerCase()) ||
        String(p.number).includes(search) ||
        (p.author_name && p.author_name.toLowerCase().includes(search.toLowerCase()));
      return matchesFilter && matchesSearch;
    });
  }, [items, filter, search]);

  // Pagination calculation
  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const validPage = Math.min(currentPage, totalPages);
  const startIndex = (validPage - 1) * pageSize;
  const paginatedPrs = filtered.slice(startIndex, startIndex + pageSize);

  const handleFilterChange = (newFilter: "all" | "merged" | "open") => {
    setFilter(newFilter);
    setCurrentPage(1);
  };

  const handleSearchChange = (val: string) => {
    setSearch(val);
    setCurrentPage(1);
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Top Header & Stat Counts */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-[#111111] tracking-tight">
              Pull Requests & Code Reviews
            </h1>
            <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-[#ECE5D8] text-[#111111] border border-[#DDD5C7]">
              {totalCount} Total
            </span>
          </div>
          <p className="text-xs text-[#6B665F] mt-0.5">
            Review decisions, discussions, and merged diff changes connected to issues.
          </p>
        </div>

        {/* Filter Buttons with Exact Numerical Counts */}
        <div className="flex items-center space-x-2 text-xs font-mono">
          <button
            onClick={() => handleFilterChange("all")}
            className={`px-3 py-1 rounded-lg uppercase transition-colors flex items-center gap-1.5 ${
              filter === "all"
                ? "bg-[#111111] text-white"
                : "bg-white border border-[#E8DECF] text-[#6B665F] hover:bg-[#FAF6EE]"
            }`}
          >
            <span>All</span>
            <span className={`px-1.5 py-0.2 rounded-full text-[10px] ${filter === "all" ? "bg-white/20 text-white" : "bg-[#ECE5D8] text-[#6B665F]"}`}>
              {totalCount}
            </span>
          </button>

          <button
            onClick={() => handleFilterChange("merged")}
            className={`px-3 py-1 rounded-lg uppercase transition-colors flex items-center gap-1.5 ${
              filter === "merged"
                ? "bg-[#111111] text-white"
                : "bg-white border border-[#E8DECF] text-[#6B665F] hover:bg-[#FAF6EE]"
            }`}
          >
            <span>Merged</span>
            <span className={`px-1.5 py-0.2 rounded-full text-[10px] ${filter === "merged" ? "bg-white/20 text-white" : "bg-purple-100 text-purple-800"}`}>
              {mergedCount}
            </span>
          </button>

          <button
            onClick={() => handleFilterChange("open")}
            className={`px-3 py-1 rounded-lg uppercase transition-colors flex items-center gap-1.5 ${
              filter === "open"
                ? "bg-[#111111] text-white"
                : "bg-white border border-[#E8DECF] text-[#6B665F] hover:bg-[#FAF6EE]"
            }`}
          >
            <span>Open</span>
            <span className={`px-1.5 py-0.2 rounded-full text-[10px] ${filter === "open" ? "bg-white/20 text-white" : "bg-emerald-100 text-emerald-800"}`}>
              {openCount}
            </span>
          </button>
        </div>
      </div>

      {/* Search Input */}
      <div className="flex items-center px-3.5 py-2 rounded-xl border border-[#E8DECF] bg-white text-xs">
        <Search className="w-3.5 h-3.5 text-[#6B665F] mr-2 shrink-0" />
        <input
          type="text"
          value={search}
          onChange={(e) => handleSearchChange(e.target.value)}
          placeholder="Filter pull requests by title, author, or #..."
          className="w-full bg-transparent border-none outline-none text-xs text-[#111111]"
        />
      </div>

      {/* Pull Requests List */}
      <div className="bg-white border border-[#E8DECF] rounded-2xl divide-y divide-[#E8DECF] shadow-sm overflow-hidden">
        {loading && items.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#6B665F] flex items-center justify-center space-x-2">
            <Loader2 className="w-4 h-4 animate-spin text-[#111111]" />
            <span>Loading pull requests...</span>
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#6B665F]">
            No pull requests found matching the filter.
          </div>
        ) : (
          paginatedPrs.map((pr) => {
            const isMerged = pr.is_merged || pr.state?.toLowerCase() === "merged";
            return (
              <div
                key={pr.number}
                className="p-4 flex items-start justify-between hover:bg-[#FAF6EE] transition-colors gap-3"
              >
                <div className="flex items-start space-x-3 min-w-0">
                  <GitPullRequest className="w-4 h-4 text-[#111111] mt-0.5 shrink-0" />
                  <div className="min-w-0">
                    <div className="flex items-center space-x-2 flex-wrap gap-y-1">
                      <span className="font-mono text-xs font-bold text-[#111111]">
                        #{pr.number}
                      </span>
                      <h3 className="text-xs md:text-sm font-semibold text-[#111111]">
                        {pr.title}
                      </h3>
                      {isMerged ? (
                        <span className="px-1.5 py-0.2 rounded font-mono text-[9px] bg-purple-50 text-purple-800 border border-purple-200 uppercase">
                          Merged
                        </span>
                      ) : (
                        <span className="px-1.5 py-0.2 rounded font-mono text-[9px] bg-emerald-50 text-emerald-800 border border-emerald-200 uppercase">
                          {pr.state || "Open"}
                        </span>
                      )}
                    </div>
                    {pr.body && (
                      <p className="text-xs text-[#6B665F] mt-1 line-clamp-1">
                        {pr.body}
                      </p>
                    )}
                    <div className="flex items-center space-x-3 text-[10px] font-mono text-[#6B665F] mt-2">
                      <span>Author: {pr.author_name || "Contributor"}</span>
                      <span>Created {new Date(pr.created_at).toLocaleDateString()}</span>
                      {pr.reviews && pr.reviews.length > 0 && (
                        <span className="flex items-center space-x-1 text-emerald-800 font-medium">
                          <CheckCircle2 className="w-3 h-3 text-emerald-600" />
                          <span>Reviewed by @{pr.reviews[0].reviewer}</span>
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {onViewDiff && (
                  <button
                    onClick={() => onViewDiff(pr.number)}
                    className="px-3 py-1.5 bg-white border border-[#E8DECF] hover:bg-[#111111] hover:text-white text-[#111111] rounded-lg text-xs font-medium transition-colors shrink-0 cursor-pointer shadow-2xs"
                  >
                    Inspect Diff
                  </button>
                )}
              </div>
            );
          })
        )}

        {/* Pagination Controls */}
        {filtered.length > pageSize && (
          <div className="p-3 bg-[#FAF6EE]/50 border-t border-[#E8DECF] flex items-center justify-between text-xs text-[#6B665F]">
            <div>
              Showing <span className="font-mono font-medium text-[#111111]">{startIndex + 1}</span> to{" "}
              <span className="font-mono font-medium text-[#111111]">
                {Math.min(startIndex + pageSize, filtered.length)}
              </span>{" "}
              of <span className="font-mono font-medium text-[#111111]">{filtered.length}</span> pull requests
            </div>

            <div className="flex items-center gap-1">
              <button
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                disabled={validPage === 1}
                className="p-1 rounded border border-[#E8DECF] bg-white hover:bg-[#F5EFE4] disabled:opacity-40 disabled:hover:bg-white text-[#111111]"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <div className="px-2 font-mono text-[11px] text-[#111111]">
                Page {validPage} of {totalPages}
              </div>
              <button
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                disabled={validPage === totalPages}
                className="p-1 rounded border border-[#E8DECF] bg-white hover:bg-[#F5EFE4] disabled:opacity-40 disabled:hover:bg-white text-[#111111]"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
