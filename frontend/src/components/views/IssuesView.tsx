"use client";

import React, { useMemo, useState } from "react";
import { BookOpen, ChevronLeft, ChevronRight, MessageSquare, Search } from "lucide-react";
import { IssueItem } from "@/lib/types";

interface IssuesViewProps {
  issues?: IssueItem[];
  totalStats?: {
    total?: number;
    open?: number;
    closed?: number;
  };
  onInvestigateIssue?: (issueNumber: number, title: string) => void;
}

export function IssuesView({
  issues = [],
  totalStats,
  onInvestigateIssue,
}: IssuesViewProps) {
  const [filter, setFilter] = useState<"all" | "open" | "closed">("all");
  const [search, setSearch] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const pageSize = 10;

  // Real issue counts
  const totalCount = totalStats?.total && totalStats.total > issues.length ? totalStats.total : issues.length;
  const openCount = useMemo(() => {
    if (totalStats?.open !== undefined && totalStats.open > 0 && totalCount > issues.length) {
      return totalStats.open;
    }
    return issues.filter((i) => i.state?.toLowerCase() === "open").length;
  }, [issues, totalStats, totalCount]);
  const closedCount = useMemo(() => {
    if (totalStats?.closed !== undefined && totalStats.closed > 0 && totalCount > issues.length) {
      return totalStats.closed;
    }
    return issues.filter((i) => i.state?.toLowerCase() === "closed").length;
  }, [issues, totalStats, totalCount]);

  const filtered = useMemo(() => {
    return issues.filter((i) => {
      const state = i.state?.toLowerCase();
      const matchesFilter =
        filter === "all" ||
        (filter === "open" && state === "open") ||
        (filter === "closed" && state === "closed");
      const matchesSearch =
        i.title.toLowerCase().includes(search.toLowerCase()) ||
        String(i.number).includes(search) ||
        (i.body && i.body.toLowerCase().includes(search.toLowerCase()));
      return matchesFilter && matchesSearch;
    });
  }, [issues, filter, search]);

  // Pagination calculation
  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const validPage = Math.min(currentPage, totalPages);
  const startIndex = (validPage - 1) * pageSize;
  const paginatedIssues = filtered.slice(startIndex, startIndex + pageSize);

  const handleFilterChange = (newFilter: "all" | "open" | "closed") => {
    setFilter(newFilter);
    setCurrentPage(1);
  };

  const handleSearchChange = (val: string) => {
    setSearch(val);
    setCurrentPage(1);
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Top Header & Stat Badges */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-[#111111] tracking-tight">
              Repository Issues & Bug Reports
            </h1>
            <span className="inline-flex items-center px-2 py-0.5 rounded text-[11px] font-mono font-medium bg-[#ECE5D8] text-[#111111] border border-[#DDD5C7]">
              {totalCount} Total
            </span>
          </div>
          <p className="text-xs text-[#6B665F] mt-0.5">
            Cross-referenced issue reports connected to pull requests and code modifications.
          </p>
        </div>

        {/* Filter Pills with Exact Counts */}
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

          <button
            onClick={() => handleFilterChange("closed")}
            className={`px-3 py-1 rounded-lg uppercase transition-colors flex items-center gap-1.5 ${
              filter === "closed"
                ? "bg-[#111111] text-white"
                : "bg-white border border-[#E8DECF] text-[#6B665F] hover:bg-[#FAF6EE]"
            }`}
          >
            <span>Closed</span>
            <span className={`px-1.5 py-0.2 rounded-full text-[10px] ${filter === "closed" ? "bg-white/20 text-white" : "bg-stone-100 text-stone-700"}`}>
              {closedCount}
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
          placeholder="Filter issues by title or #..."
          className="w-full bg-transparent border-none outline-none text-xs text-[#111111]"
        />
      </div>

      {/* Issues List Card */}
      <div className="bg-white border border-[#E8DECF] rounded-2xl divide-y divide-[#E8DECF] shadow-sm overflow-hidden">
        {filtered.length === 0 ? (
          <div className="p-8 text-center text-xs text-[#6B665F]">
            No issues match the selected filter.
          </div>
        ) : (
          paginatedIssues.map((iss) => {
            const isOpen = iss.state?.toLowerCase() === "open";
            return (
              <div
                key={iss.number}
                className="p-4 flex items-start justify-between hover:bg-[#FAF6EE] transition-colors"
              >
                <div className="flex items-start space-x-3">
                  <BookOpen className="w-4 h-4 text-[#111111] mt-0.5 shrink-0" />
                  <div>
                    <div className="flex items-center space-x-2">
                      <span className="font-mono text-xs font-bold text-[#111111]">
                        #{iss.number}
                      </span>
                      <h3 className="text-xs md:text-sm font-semibold text-[#111111]">
                        {iss.title}
                      </h3>
                      <span
                        className={`px-1.5 py-0.2 rounded font-mono text-[9px] uppercase border ${
                          isOpen
                            ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                            : "bg-stone-100 text-stone-700 border-stone-200"
                        }`}
                      >
                        {iss.state || "open"}
                      </span>
                    </div>
                    {iss.body && (
                      <p className="text-xs text-[#6B665F] mt-1 line-clamp-1">
                        {iss.body}
                      </p>
                    )}
                    <div className="flex items-center space-x-3 text-[10px] font-mono text-[#6B665F] mt-2">
                      <span>Opened on {new Date(iss.created_at).toLocaleDateString()}</span>
                      {iss.closed_at && (
                        <span>Closed on {new Date(iss.closed_at).toLocaleDateString()}</span>
                      )}
                      {iss.comments_count !== undefined && (
                        <span className="flex items-center space-x-1">
                          <MessageSquare className="w-3 h-3" />
                          <span>{iss.comments_count} comments</span>
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                {onInvestigateIssue && (
                  <button
                    onClick={() => onInvestigateIssue(iss.number, iss.title)}
                    className="px-3 py-1 bg-white border border-[#E8DECF] hover:bg-[#F5EFE4] text-[#111111] rounded-lg text-xs font-medium transition-colors shrink-0"
                  >
                    Investigate
                  </button>
                )}
              </div>
            );
          })
        )}

        {/* Pagination Bar */}
        {filtered.length > pageSize && (
          <div className="p-3 bg-[#FAF6EE]/50 border-t border-[#E8DECF] flex items-center justify-between text-xs text-[#6B665F]">
            <div>
              Showing <span className="font-mono font-medium text-[#111111]">{startIndex + 1}</span> to{" "}
              <span className="font-mono font-medium text-[#111111]">
                {Math.min(startIndex + pageSize, filtered.length)}
              </span>{" "}
              of <span className="font-mono font-medium text-[#111111]">{filtered.length}</span> issues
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
