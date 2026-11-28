"use client";

import React, { useState, useEffect, useMemo, useRef } from "react";
import {
  AlertTriangle,
  Award,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Code2,
  Copy,
  FileCode,
  Flame,
  GitCommit,
  GitMerge,
  GitPullRequest,
  ListOrdered,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TestTube2,
  TrendingUp,
  UserCheck,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import {
  fetchContributorVelocity,
  fetchIssueExplanation,
  fetchNextContributionRecommendations,
  fetchPrepareBeforeEdit,
  fetchWhatCanBreak,
} from "@/lib/api";
import {
  ContributorVelocityData,
  IssueExplanation,
  NextContributionData,
  PrepareEditData,
  WhatCanBreakData,
} from "@/lib/types";

export function ContributorView({
  repositoryId,
  issueNumbers = [],
  symbolNames = [],
}: { repositoryId: string; issueNumbers?: number[]; symbolNames?: string[] }) {
  const [activeSubTab, setActiveSubTab] = useState<
    "explainer" | "prepare" | "what-can-break" | "recommendations" | "velocity"
  >("explainer");

  // State for Issue Explainer
  const [selectedIssueNumber, setSelectedIssueNumber] = useState(issueNumbers[0] || 0);
  const [issueData, setIssueData] = useState<IssueExplanation | null>(null);
  const [loadingIssue, setLoadingIssue] = useState(false);

  // Filtered named symbols (deduplicated and removing anonymous closures)
  const filteredSymbols = useMemo(() => {
    return Array.from(new Set(symbolNames)).filter(
      (name) => name && !name.toLowerCase().includes("anonymous")
    );
  }, [symbolNames]);

  // State for Prepare Before Edit
  const [selectedSymbol, setSelectedSymbol] = useState(filteredSymbols[0] || symbolNames[0] || "");
  const [prepareData, setPrepareData] = useState<PrepareEditData | null>(null);
  const [checkedItems, setCheckedItems] = useState<Record<string, boolean>>({});
  const [copiedCmd, setCopiedCmd] = useState<boolean>(false);

  const toggleCheckItem = (id: string) => {
    setCheckedItems((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  // State for What Can Break
  const [whatCanBreakData, setWhatCanBreakData] = useState<WhatCanBreakData | null>(null);

  // State for Next Recommendations
  const [recommendationsData, setRecommendationsData] = useState<NextContributionData | null>(null);

  // State for Contributor Velocity (OnboardIQ style)
  const [velocityData, setVelocityData] = useState<ContributorVelocityData | null>(null);

  // Matching column heights and responsive check
  const leftColRef = useRef<HTMLDivElement>(null);
  const [leftColHeight, setLeftColHeight] = useState<number | null>(null);
  const [isLargeScreen, setIsLargeScreen] = useState(false);

  useEffect(() => {
    const checkScreen = () => {
      setIsLargeScreen(typeof window !== "undefined" && window.innerWidth >= 1024);
    };
    checkScreen();
    window.addEventListener("resize", checkScreen);
    return () => window.removeEventListener("resize", checkScreen);
  }, []);

  useEffect(() => {
    if (!leftColRef.current) return;
    const updateHeight = () => {
      if (leftColRef.current) {
        setLeftColHeight(leftColRef.current.offsetHeight);
      }
    };
    updateHeight();
    const observer = new ResizeObserver(updateHeight);
    observer.observe(leftColRef.current);
    return () => observer.disconnect();
  }, [issueData, activeSubTab]);

  useEffect(() => {
    setSelectedIssueNumber(issueNumbers[0] || 0);
  }, [issueNumbers]);

  useEffect(() => {
    if (filteredSymbols.length > 0) {
      if (!selectedSymbol || !filteredSymbols.includes(selectedSymbol)) {
        setSelectedSymbol(filteredSymbols[0]);
      }
    } else if (symbolNames.length > 0) {
      setSelectedSymbol(symbolNames[0]);
    }
  }, [filteredSymbols, symbolNames]);

  useEffect(() => {
    if (!repositoryId || !selectedIssueNumber) {
      setIssueData(null);
      setLoadingIssue(false);
      return;
    }
    setLoadingIssue(true);
    fetchIssueExplanation(repositoryId, selectedIssueNumber)
      .then(setIssueData)
      .catch(() => setIssueData(null))
      .finally(() => setLoadingIssue(false));
  }, [repositoryId, selectedIssueNumber]);

  useEffect(() => {
    if (!repositoryId || !selectedSymbol) {
      setPrepareData(null);
      setWhatCanBreakData(null);
      return;
    }
    fetchPrepareBeforeEdit(repositoryId, selectedSymbol).then(setPrepareData).catch(() => setPrepareData(null));
    fetchWhatCanBreak(repositoryId, selectedSymbol).then(setWhatCanBreakData).catch(() => setWhatCanBreakData(null));
  }, [repositoryId, selectedSymbol]);

  useEffect(() => {
    if (!repositoryId) {
      setRecommendationsData(null);
      return;
    }
    fetchNextContributionRecommendations(repositoryId, "")
      .then(setRecommendationsData)
      .catch(() => setRecommendationsData(null));

    fetchContributorVelocity(repositoryId)
      .then(setVelocityData)
      .catch(() => setVelocityData(null));
  }, [repositoryId]);

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center px-2 py-0.5 rounded-full bg-[#E8DECF] text-[10px] font-mono text-[#111111] mb-1">
            <Sparkles className="w-3 h-3 mr-1" />
            Repository Intelligence Copilot
          </div>
          <h1 className="text-xl font-bold text-[#111111] tracking-tight">
            Contributor Copilot & Knowledge
          </h1>
          <p className="text-xs text-[#6B665F]">
            Grounded assistance for onboarding contributors, step-by-step planners, and safe code editing.
          </p>
        </div>

        {/* Sub-navigation tabs */}
        <div className="flex items-center bg-white border border-[#E8DECF] p-1 rounded-xl shadow-xs overflow-x-auto">
          {[
            { id: "explainer", label: "Issue Explainer & Plan", icon: BookOpen },
            { id: "prepare", label: "# Prepare Before Edit", icon: Code2 },
            { id: "what-can-break", label: "What Can Break?", icon: AlertTriangle },
            { id: "recommendations", label: "Next Contributions", icon: Award },
            { id: "velocity", label: "Velocity Stats", icon: TrendingUp },
          ].map((tab) => {
            const Icon = tab.icon;
            const isActive = activeSubTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveSubTab(tab.id as any)}
                className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-all ${
                  isActive
                    ? "bg-[#111111] text-white shadow-xs"
                    : "text-[#6B665F] hover:text-[#111111] hover:bg-[#FAF6EE]"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 1. ISSUE EXPLAINER & 6-STEP CONTRIBUTION PLANNER */}
      {activeSubTab === "explainer" && (
        <div className="space-y-6">
          {/* Issue Selector Bar */}
          <div className="bg-white border border-[#E8DECF] rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xs overflow-hidden">
            <div className="flex items-center space-x-2.5 min-w-0 flex-1 overflow-hidden">
              <span className="text-xs font-mono text-[#6B665F] uppercase shrink-0 whitespace-nowrap font-semibold">
                Select Issue:
              </span>
              <div
                className="flex items-center space-x-2 overflow-x-auto py-1 px-1 min-w-0 flex-1 scroll-smooth"
                style={{ scrollbarWidth: "thin" }}
              >
                {issueNumbers.map((num) => (
                  <button
                    key={num}
                    onClick={() => setSelectedIssueNumber(num)}
                    className={`px-3 py-1 rounded-lg text-xs font-mono transition-colors shrink-0 cursor-pointer ${
                      selectedIssueNumber === num
                        ? "bg-[#111111] text-white font-bold shadow-xs"
                        : "bg-[#FAF6EE] text-[#111111] border border-[#E8DECF] hover:border-[#111111]"
                    }`}
                  >
                    #{num}
                  </button>
                ))}
              </div>
            </div>
            <span className="text-[11px] font-mono text-[#6B665F] shrink-0 whitespace-nowrap pl-2 hidden sm:inline-block">
              Grounded in repository history & code links
            </span>
          </div>

          {loadingIssue ? (
            <div className="p-12 text-center text-xs font-mono text-[#6B665F] bg-white rounded-xl border border-[#E8DECF]">
              Analyzing issue #{selectedIssueNumber} against repository evidence...
            </div>
          ) : !issueData ? (
            <div className="p-12 text-center text-xs font-mono text-[#6B665F] bg-white rounded-xl border border-[#E8DECF]">
              No indexed issues are available for this repository.
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Left Column: 9-Point Issue Intelligence Breakdown (7 cols) */}
              <div ref={leftColRef} className="lg:col-span-7 space-y-4">
                {/* 1. ISSUE SUMMARY */}
                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F]">
                      Issue #{issueData.issue_number} Summary
                    </span>
                    <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[10px] font-mono font-medium">
                      {issueData.issue_summary.state.toUpperCase()}
                    </span>
                  </div>
                  <h2 className="text-base font-bold text-[#111111] mb-2">
                    {issueData.issue_summary.title}
                  </h2>
                  <p className="text-xs text-[#6B665F] leading-relaxed mb-3">
                    {issueData.issue_summary.body}
                  </p>
                  <div className="flex items-center space-x-3 text-[11px] font-mono text-[#6B665F]">
                    <span>Author: @{issueData.issue_summary.author}</span>
                    <span>•</span>
                    <span>Comments: {issueData.issue_summary.comments_count}</span>
                  </div>
                </div>

                {/* 2. WHAT THE PROJECT EXPECTS */}
                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
                  <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-[#111111] mb-3 flex items-center">
                    <CheckCircle2 className="w-3.5 h-3.5 mr-1.5 text-emerald-700" />
                    What the Project Expects
                  </h3>
                  <ul className="space-y-1.5 text-xs text-[#6B665F]">
                    {issueData.what_the_project_expects.map((exp, i) => (
                      <li key={i} className="flex items-start">
                        <span className="text-[#111111] mr-2">•</span>
                        <span>{exp}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* 3 & 4. RELEVANT FILES & RELEVANT FUNCTIONS */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
                    <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2 flex items-center">
                      <FileCode className="w-3 h-3 mr-1 text-[#111111]" />
                      Relevant Files
                    </h4>
                    <div className="space-y-1.5">
                      {issueData.relevant_files.map((rf, idx) => (
                        <div key={idx} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs">
                          <p className="font-mono text-[11px] text-[#111111] truncate">{rf.path}</p>
                          {rf.reason && <p className="text-[10px] text-[#6B665F] mt-0.5">{rf.reason}</p>}
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
                    <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2 flex items-center">
                      <Code2 className="w-3 h-3 mr-1 text-[#111111]" />
                      Relevant Functions
                    </h4>
                    <div className="space-y-1.5">
                      {issueData.relevant_functions.map((fn, idx) => (
                        <div key={idx} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs">
                          <p className="font-mono text-[11px] font-medium text-[#111111]">{fn.name}()</p>
                          <p className="text-[10px] font-mono text-[#6B665F] truncate">{fn.file_path}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* 5, 6 & 7. HISTORICAL CONTEXT, SIMILAR PRs, IMPORTANT TESTS */}
                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs space-y-4">
                  <div>
                    <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2 flex items-center">
                      <GitCommit className="w-3.5 h-3.5 mr-1.5 text-[#111111]" />
                      Historical Context
                    </h4>
                    <div className="space-y-1">
                      {issueData.historical_context.map((c, i) => (
                        <div key={i} className="flex items-center justify-between text-xs py-1 border-b border-[#FAF6EE] last:border-0">
                          <span className="font-mono text-[11px] text-[#111111]">{c.message}</span>
                          <span className="font-mono text-[10px] text-[#6B665F]">{c.sha}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="pt-2 border-t border-[#E8DECF]">
                    <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2 flex items-center">
                      <GitPullRequest className="w-3.5 h-3.5 mr-1.5 text-[#111111]" />
                      Similar Pull Requests
                    </h4>
                    <div className="space-y-1">
                      {issueData.similar_prs.map((pr, i) => (
                        <div key={i} className="flex items-center justify-between text-xs py-1">
                          <span className="text-[#111111]">PR #{pr.number}: {pr.title}</span>
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-[#FAF6EE] text-[#6B665F]">
                            {pr.state}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="pt-2 border-t border-[#E8DECF]">
                    <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2 flex items-center">
                      <TestTube2 className="w-3.5 h-3.5 mr-1.5 text-[#111111]" />
                      Important Tests
                    </h4>
                    <div className="space-y-1">
                      {issueData.important_tests.map((t, i) => (
                        <div key={i} className="font-mono text-[11px] text-[#111111] bg-[#FAF6EE] p-2 rounded-lg border border-[#E8DECF]">
                          {t.path}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* 9. POSSIBLE IMPACT */}
                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
                  <div className="flex items-center space-x-2 text-amber-800 text-xs font-bold font-mono uppercase mb-2">
                    <AlertTriangle className="w-4 h-4 text-amber-600" />
                    <span>Possible Impact & Risks (Severity: {issueData.possible_impact.level.toUpperCase()})</span>
                  </div>
                  <p className="text-xs text-[#6B665F] mb-3">
                    {issueData.possible_impact.summary}
                  </p>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px]">
                    {issueData.possible_impact.risk_factors.map((rf, i) => (
                      <div key={i} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-[#111111]">
                        {rf}
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Right Column: 6-Step Contribution Planner (5 cols) */}
              <div
                className="lg:col-span-5 flex flex-col min-h-0"
                style={
                  isLargeScreen && leftColHeight
                    ? { height: `${leftColHeight}px`, maxHeight: `${leftColHeight}px` }
                    : undefined
                }
              >
                <div className="p-4 bg-[#FAF6EE] border border-[#E8DECF] rounded-xl shrink-0 mb-3">
                  <div className="flex items-center space-x-2 text-xs font-bold text-[#111111] uppercase tracking-wider mb-1">
                    <ListOrdered className="w-4 h-4" />
                    <span>6-Step Contribution Plan</span>
                  </div>
                  <p className="text-[11px] text-[#6B665F]">
                    Derived from real repository facts, symbols, test files, and past PRs.
                  </p>
                </div>

                <div
                  className="flex-1 overflow-y-auto space-y-3 min-h-0 pr-1.5 scroll-smooth"
                  style={{ scrollbarWidth: "thin" }}
                >
                  {issueData.suggested_plan.map((step) => (
                    <div
                      key={step.step}
                      className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs hover:border-[#111111] transition-all"
                    >
                      <div className="flex items-center justify-between mb-1.5">
                        <span className="text-[10px] font-mono uppercase font-bold px-2 py-0.5 rounded-md bg-[#111111] text-white">
                          Step {step.step}
                        </span>
                        <span className="text-xs font-semibold text-[#111111] truncate ml-2">
                          {step.title}
                        </span>
                      </div>
                      <p className="text-xs text-[#6B665F] leading-relaxed mb-2.5">
                        {step.description}
                      </p>
                      <div className="bg-[#FAF6EE] p-2 rounded-lg border border-[#E8DECF] text-[11px] font-mono text-[#111111] mb-2">
                        <span className="text-[#6B665F]">Evidence: </span>{step.evidence}
                      </div>
                      <div className="space-y-1">
                        {step.action_items.map((act, idx) => (
                          <div key={idx} className="flex items-center text-[11px] text-[#6B665F]">
                            <ChevronRight className="w-3 h-3 text-[#111111] mr-1 shrink-0" />
                            <span>{act}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 2. # PREPARE ME BEFORE I EDIT */}
      {activeSubTab === "prepare" && prepareData && (
        <div className="space-y-6">
          <div className="bg-white border border-[#E8DECF] rounded-xl p-4 flex items-center justify-between shadow-xs">
            <div className="flex items-center space-x-3 w-full sm:w-auto">
              <span className="text-xs font-mono text-[#6B665F] uppercase font-bold tracking-wider shrink-0 flex items-center">
                <Code2 className="w-3.5 h-3.5 mr-1.5 text-[#111111]" />
                Inspect Function:
              </span>
              <div className="relative flex-1 sm:w-80">
                <select
                  value={selectedSymbol}
                  onChange={(e) => setSelectedSymbol(e.target.value)}
                  aria-label="Select function to inspect"
                  className="w-full appearance-none bg-[#FAF6EE] text-[#111111] border border-[#E8DECF] rounded-lg pl-3.5 pr-9 py-2 text-xs font-mono font-semibold focus:outline-none focus:border-[#111111] hover:border-[#6B665F] cursor-pointer transition-colors shadow-2xs"
                >
                  {filteredSymbols.map((name) => (
                    <option key={name} value={name}>
                      {name}()
                    </option>
                  ))}
                </select>
                <div className="pointer-events-none absolute inset-y-0 right-0 flex items-center px-2.5 text-[#6B665F]">
                  <ChevronDown className="w-4 h-4" />
                </div>
              </div>
            </div>
            <span className="hidden sm:inline-block text-[11px] font-mono text-[#6B665F]">
              {filteredSymbols.length} functions available
            </span>
          </div>

          <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-xs space-y-6">
            <div className="border-b border-[#E8DECF] pb-4">
              <span className="text-xs font-mono uppercase text-[#6B665F] tracking-widest block mb-1">
                # PREPARE ME BEFORE I EDIT
              </span>
              <h2 className="text-xl font-bold font-mono text-[#111111]">
                {prepareData.symbol_name}()
              </h2>
              <p className="text-xs text-[#6B665F] mt-1">
                {prepareData.purpose}
              </p>
            </div>

            {/* Merge Conflict & Active PR Overlap Alert Banner */}
            {prepareData.conflict_risks && (
              <div
                className={`p-4 rounded-xl border ${
                  prepareData.conflict_risks.overlapping_prs.length > 0
                    ? "bg-amber-50/70 border-amber-300 text-amber-950"
                    : "bg-emerald-50/70 border-emerald-300 text-emerald-950"
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-start space-x-3">
                    <div
                      className={`p-2 rounded-lg shrink-0 mt-0.5 ${
                        prepareData.conflict_risks.overlapping_prs.length > 0
                          ? "bg-amber-100 text-amber-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      <GitMerge className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="flex items-center space-x-2">
                        <h3 className="text-xs font-mono font-bold uppercase tracking-wider">
                          Merge Conflict Prevention & Active PR Overlap
                        </h3>
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded-full font-bold uppercase ${
                            prepareData.conflict_risks.churn_level === "high"
                              ? "bg-rose-100 text-rose-800 border border-rose-200"
                              : prepareData.conflict_risks.churn_level === "moderate"
                              ? "bg-amber-100 text-amber-800 border border-amber-200"
                              : "bg-emerald-100 text-emerald-800 border border-emerald-200"
                          }`}
                        >
                          Churn Level: {prepareData.conflict_risks.churn_level}
                        </span>
                      </div>

                      {prepareData.conflict_risks.overlapping_prs.length > 0 ? (
                        <div className="mt-2 space-y-2">
                          <p className="text-xs">
                            <strong className="font-semibold text-rose-700">Caution:</strong>{" "}
                            {prepareData.conflict_risks.overlapping_prs.length} active open pull request(s) are currently modifying this file or its module. Coordinate or rebase frequently to avoid painful conflicts:
                          </p>
                          <div className="flex flex-wrap gap-2 pt-1">
                            {prepareData.conflict_risks.overlapping_prs.map((pr) => (
                              <div
                                key={pr.number}
                                className="px-2.5 py-1.5 rounded-lg bg-white/90 border border-amber-300 text-xs font-mono flex items-center space-x-2 shadow-2xs"
                              >
                                <GitPullRequest className="w-3.5 h-3.5 text-amber-700 shrink-0" />
                                <span className="font-bold text-[#111111]">#{pr.number}</span>
                                <span className="text-[#6B665F] truncate max-w-[220px]" title={pr.title}>
                                  {pr.title}
                                </span>
                                {pr.author && <span className="text-[10px] text-amber-800">@{pr.author}</span>}
                              </div>
                            ))}
                          </div>
                        </div>
                      ) : (
                        <p className="text-xs text-emerald-800 mt-1">
                          No active open pull requests are currently modifying this file. Your branch is safe to fork and edit cleanly.
                        </p>
                      )}

                      {/* Conflict Warnings & Guidance Points */}
                      {prepareData.conflict_risks.warnings && prepareData.conflict_risks.warnings.length > 0 && (
                        <ul className="mt-2.5 space-y-1 text-xs text-[#6B665F]">
                          {prepareData.conflict_risks.warnings.map((w, i) => (
                            <li key={i} className="flex items-center space-x-2">
                              <span className="w-1.5 h-1.5 rounded-full bg-[#6B665F] shrink-0" />
                              <span>{w}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Security Guardrails (Pre-Commit Audit) */}
            {prepareData.security_guardrails && prepareData.security_guardrails.length > 0 && (
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-xs font-mono font-bold uppercase text-[#111111] flex items-center">
                    <ShieldCheck className="w-4 h-4 mr-1.5 text-emerald-700" />
                    Security & Vulnerability Guardrails (Pre-commit Audit)
                  </h3>
                  <span className="text-[10px] font-mono text-[#6B665F]">
                    Strict compliance required for merge
                  </span>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {prepareData.security_guardrails.map((guard, idx) => (
                    <div
                      key={idx}
                      className="p-3.5 rounded-xl bg-[#FAF6EE] border border-[#E8DECF] flex flex-col justify-between space-y-2 hover:border-[#111111] transition-colors"
                    >
                      <div>
                        <div className="flex items-center justify-between mb-1.5">
                          <span className="text-[10px] font-mono uppercase font-bold tracking-wider text-[#6B665F]">
                            Guardrail #{idx + 1}
                          </span>
                          <span
                            className={`text-[9px] font-mono uppercase px-1.5 py-0.5 rounded font-bold ${
                              guard.level === "critical"
                                ? "bg-rose-100 text-rose-800 border border-rose-200"
                                : guard.level === "warning"
                                ? "bg-amber-100 text-amber-800 border border-amber-200"
                                : "bg-blue-100 text-blue-800 border border-blue-200"
                            }`}
                          >
                            {guard.level}
                          </span>
                        </div>
                        <h4 className="text-xs font-bold text-[#111111]">{guard.title}</h4>
                        <p className="text-[11px] text-[#6B665F] mt-1 leading-relaxed">
                          {guard.detail}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Interactive Pre-Flight Checklist */}
            <div>
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-xs font-mono font-bold uppercase text-[#111111] flex items-center">
                  <ListOrdered className="w-4 h-4 mr-1.5 text-[#111111]" />
                  Interactive Pre-Flight Checklist
                </h3>
                {prepareData.checklist && prepareData.checklist.length > 0 && (
                  <div className="flex items-center space-x-2">
                    <span className="text-xs font-mono text-[#6B665F]">
                      {prepareData.checklist.filter((item) => checkedItems[item.id]).length} /{" "}
                      {prepareData.checklist.length} Completed
                    </span>
                    <div className="w-20 h-2 bg-[#E8DECF] rounded-full overflow-hidden">
                      <div
                        className="h-full bg-emerald-600 transition-all duration-300"
                        style={{
                          width: `${
                            (prepareData.checklist.filter((item) => checkedItems[item.id]).length /
                              prepareData.checklist.length) *
                            100
                          }%`,
                        }}
                      />
                    </div>
                  </div>
                )}
              </div>

              <div className="space-y-2 bg-[#FAF6EE] p-4 rounded-xl border border-[#E8DECF]">
                {prepareData.checklist && prepareData.checklist.length > 0 ? (
                  prepareData.checklist.map((item) => {
                    const isChecked = !!checkedItems[item.id];
                    return (
                      <div
                        key={item.id}
                        onClick={() => toggleCheckItem(item.id)}
                        className={`p-3 rounded-lg border transition-all cursor-pointer flex items-start space-x-3 ${
                          isChecked
                            ? "bg-emerald-50/60 border-emerald-300 text-emerald-950"
                            : "bg-white border-[#E8DECF] hover:border-[#111111] text-[#111111]"
                        }`}
                      >
                        <div
                          className={`w-4 h-4 rounded mt-0.5 flex items-center justify-center shrink-0 border transition-colors ${
                            isChecked
                              ? "bg-emerald-600 border-emerald-600 text-white"
                              : "border-[#6B665F] bg-white"
                          }`}
                        >
                          {isChecked && <Check className="w-3 h-3" />}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center space-x-2 mb-0.5">
                            <span
                              className={`text-[9px] font-mono uppercase px-1.5 py-0.5 rounded font-bold ${
                                isChecked
                                  ? "bg-emerald-100 text-emerald-800"
                                  : "bg-[#FAF6EE] text-[#6B665F] border border-[#E8DECF]"
                              }`}
                            >
                              {item.category}
                            </span>
                            <span
                              className={`text-xs font-semibold ${
                                isChecked ? "line-through text-emerald-900" : "text-[#111111]"
                              }`}
                            >
                              {item.title}
                            </span>
                          </div>
                          <p
                            className={`text-[11px] leading-relaxed ${
                              isChecked ? "text-emerald-700" : "text-[#6B665F]"
                            }`}
                          >
                            {item.description}
                          </p>
                        </div>
                      </div>
                    );
                  })
                ) : (
                  prepareData.things_to_watch.map((item, i) => (
                    <div key={i} className="flex items-start text-xs text-[#111111]">
                      <span className="text-[#6B665F] mr-2 font-mono">[{i + 1}]</span>
                      <span>{item}</span>
                    </div>
                  ))
                )}
              </div>
            </div>

            {/* Verification Terminal Commands Card */}
            {prepareData.verification_commands && prepareData.verification_commands.length > 0 && (
              <div className="p-4 rounded-xl bg-[#111111] text-white space-y-3">
                <div className="flex items-center justify-between border-b border-white/10 pb-2">
                  <div className="flex items-center space-x-2">
                    <div className="w-2.5 h-2.5 rounded-full bg-rose-500" />
                    <div className="w-2.5 h-2.5 rounded-full bg-amber-500" />
                    <div className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                    <span className="text-xs font-mono text-[#FAF6EE] font-bold ml-2">
                      Local Verification Suite (Run Before Submitting PR)
                    </span>
                  </div>
                  <button
                    onClick={() => {
                      const allCmds = prepareData.verification_commands?.join("\n");
                      if (allCmds) {
                        navigator.clipboard.writeText(allCmds);
                        setCopiedCmd(true);
                        setTimeout(() => setCopiedCmd(false), 2000);
                      }
                    }}
                    className="flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-xs font-mono transition-colors"
                  >
                    {copiedCmd ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                        <span className="text-emerald-400">Copied</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5 text-white/70" />
                        <span className="text-white/70">Copy All Commands</span>
                      </>
                    )}
                  </button>
                </div>
                <div className="space-y-1.5 font-mono text-xs">
                  {prepareData.verification_commands.map((cmd, idx) => (
                    <div key={idx} className="bg-black/50 p-2 rounded-md border border-white/10 text-emerald-400 font-mono text-xs overflow-x-auto select-all">
                      $ {cmd}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Architectural Knowledge Grid (Callers, Dependencies, History, Bugs, Tests) */}
            <div className="border-t border-[#E8DECF] pt-6">
              <span className="text-[10px] font-mono uppercase tracking-widest text-[#6B665F] block mb-4">
                Architectural Call Graph & Repository Context
              </span>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Left Column */}
                <div className="space-y-5">
                  <div>
                    <h3 className="text-xs font-mono font-bold uppercase text-[#111111] mb-2 flex items-center">
                      <Code2 className="w-3.5 h-3.5 mr-1.5" />
                      Important Callers ({prepareData.important_callers.length})
                    </h3>
                    <div className="space-y-1.5">
                      {prepareData.important_callers.map((c, i) => (
                        <div key={i} className="p-2.5 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs">
                          <span className="font-mono font-medium text-[#111111]">{c.name}()</span>
                          {c.file && <p className="text-[10px] font-mono text-[#6B665F] truncate">{c.file}</p>}
                        </div>
                      ))}
                    </div>
                  </div>

                  <div>
                    <h3 className="text-xs font-mono font-bold uppercase text-[#111111] mb-2 flex items-center">
                      <FileCode className="w-3.5 h-3.5 mr-1.5" />
                      Dependencies
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {prepareData.dependencies.map((d, i) => (
                        <span key={i} className="px-2.5 py-1 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] font-mono text-xs text-[#111111]">
                          {d}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div>
                    <h3 className="text-xs font-mono font-bold uppercase text-[#111111] mb-2 flex items-center">
                      <GitCommit className="w-3.5 h-3.5 mr-1.5" />
                      History & Previous Commits
                    </h3>
                    <div className="space-y-1.5">
                      {prepareData.history.map((h, i) => (
                        <div key={i} className="p-2.5 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs flex items-center justify-between">
                          <span className="truncate mr-2 text-[#111111]">{h.message}</span>
                          <span className="font-mono text-[10px] text-[#6B665F] shrink-0">{h.sha}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Right Column */}
                <div className="space-y-5">
                  <div>
                    <h3 className="text-xs font-mono font-bold uppercase text-amber-800 mb-2 flex items-center">
                      <ShieldAlert className="w-3.5 h-3.5 mr-1.5 text-amber-600" />
                      Previous Bugs & Regressions
                    </h3>
                    <div className="space-y-1.5">
                      {prepareData.previous_bugs.map((b, i) => (
                        <div key={i} className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
                          <span className="font-mono text-[10px] font-bold block">{b.sha}</span>
                          <span>{b.summary}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div>
                    <h3 className="text-xs font-mono font-bold uppercase text-[#111111] mb-2 flex items-center">
                      <TestTube2 className="w-3.5 h-3.5 mr-1.5" />
                      Important Tests
                    </h3>
                    <div className="space-y-1.5">
                      {prepareData.important_tests.map((t, i) => (
                        <div key={i} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs font-mono text-[#111111]">
                          {typeof t === "string" ? t : t.path}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* 3. WHAT CAN BREAK? (RISK & IMPACT MATRIX) */}
      {activeSubTab === "what-can-break" && whatCanBreakData && (
        <div className="space-y-6">
          <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-xs space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#E8DECF] pb-4">
              <div>
                <span className="text-[10px] font-mono uppercase tracking-widest text-[#6B665F] block">
                  Impact Analysis & Dependency Graph
                </span>
                <h2 className="text-lg font-bold text-[#111111]">
                  What Can Break if `{whatCanBreakData.symbol_name}` is Modified?
                </h2>
              </div>

              {/* Confidence Meter */}
              <div className="px-4 py-2 rounded-xl bg-[#FAF6EE] border border-[#E8DECF] flex items-center space-x-3">
                <span className="text-xs font-mono text-[#6B665F]">Confidence:</span>
                <div className="flex items-center space-x-1.5">
                  <span className="text-sm font-mono font-bold text-[#111111]">
                    {Math.round(whatCanBreakData.confidence.score * 100)}%
                  </span>
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-medium">
                    {whatCanBreakData.confidence.level}
                  </span>
                </div>
              </div>
            </div>

            <p className="text-xs text-[#6B665F] leading-relaxed">
              {whatCanBreakData.potential_impact.summary}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="bg-[#FAF6EE] p-4 rounded-xl border border-[#E8DECF]">
                <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2">
                  Callers at Risk
                </h4>
                <div className="space-y-1 text-xs font-mono text-[#111111]">
                  {whatCanBreakData.evidence.callers.map((c, i) => (
                    <div key={i} className="truncate">• {c}</div>
                  ))}
                </div>
              </div>

              <div className="bg-[#FAF6EE] p-4 rounded-xl border border-[#E8DECF]">
                <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2">
                  Required Test Suites
                </h4>
                <div className="space-y-1 text-xs font-mono text-[#111111]">
                  {whatCanBreakData.evidence.tests.map((t, i) => (
                    <div key={i} className="truncate">• {t}</div>
                  ))}
                </div>
              </div>

              <div className="bg-[#FAF6EE] p-4 rounded-xl border border-[#E8DECF]">
                <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2">
                  Previous Breaking Changes
                </h4>
                <div className="space-y-1 text-xs text-[#111111]">
                  {whatCanBreakData.evidence.previous_breaking_changes.map((b, i) => (
                    <div key={i}>• {b}</div>
                  ))}
                </div>
              </div>
            </div>

            <div className="p-3 bg-[#FAF6EE] rounded-xl border border-[#E8DECF] text-[11px] font-mono text-[#6B665F]">
              Grounding Rationale: {whatCanBreakData.confidence.rationale}
            </div>
          </div>
        </div>
      )}

      {/* 4. NEXT CONTRIBUTION RECOMMENDATIONS */}
      {activeSubTab === "recommendations" && recommendationsData && (
        <div className="space-y-6">
          {/* Celebration Banner */}
          <div className="bg-[#111111] text-white rounded-2xl p-6 relative overflow-hidden shadow-sm">
            <div className="relative z-10 space-y-2">
              <span className="inline-flex items-center px-2.5 py-1 rounded-full bg-white/10 text-xs font-mono text-white/90">
                <Flame className="w-3.5 h-3.5 mr-1 text-amber-400" />
                Contributor Milestone Reached
              </span>
              <h2 className="text-2xl font-bold tracking-tight">
                &ldquo;{recommendationsData.celebration.headline}&rdquo;
              </h2>
              <p className="text-xs text-white/80 max-w-2xl leading-relaxed">
                {recommendationsData.celebration.subtext}
              </p>
            </div>
          </div>

          <div>
            <div className="mb-4">
              <h3 className="text-base font-bold text-[#111111]">
                Recommended Next Issues ({recommendationsData.recommendations.length})
              </h3>
              <p className="text-xs text-[#6B665F]">
                Matching your experience with the {recommendationsData.subsystem} subsystem, difficulty ratings, and beginner-friendly labels.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {recommendationsData.recommendations.map((rec) => (
                <div
                  key={rec.issue_number}
                  className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs flex flex-col justify-between hover:border-[#111111] transition-all"
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-mono font-bold text-[#111111]">
                        Issue #{rec.issue_number}
                      </span>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-[#FAF6EE] text-[#111111] border border-[#E8DECF]">
                        {rec.difficulty}
                      </span>
                    </div>

                    <h4 className="text-sm font-bold text-[#111111] line-clamp-2">
                      {rec.title}
                    </h4>

                    <div className="flex flex-wrap gap-1">
                      {rec.labels.map((l, i) => (
                        <span key={i} className="text-[9px] font-mono px-2 py-0.5 rounded-md bg-[#FAF6EE] text-[#6B665F]">
                          {l}
                        </span>
                      ))}
                    </div>

                    <div className="p-3 bg-[#FAF6EE] rounded-lg border border-[#E8DECF] text-xs text-[#111111] leading-relaxed">
                      <span className="font-semibold block text-[10px] font-mono uppercase text-[#6B665F] mb-1">
                        Recommended because...
                      </span>
                      {rec.reason}
                    </div>
                  </div>

                  <button
                    onClick={() => {
                      setSelectedIssueNumber(rec.issue_number);
                      setActiveSubTab("explainer");
                    }}
                    className="mt-4 w-full py-2 rounded-lg bg-[#111111] text-white text-xs font-medium hover:bg-black transition-colors"
                  >
                    Investigate with Copilot
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* 5. VELOCITY & ACTIVITY STATS */}
      {activeSubTab === "velocity" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
              <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
                <UserCheck className="w-4 h-4" />
                <span className="text-[10px] font-mono uppercase">Active Core</span>
              </div>
              <p className="text-xl font-bold font-mono text-[#111111]">
                {velocityData?.active_core ?? 1}
              </p>
              <p className="text-[11px] text-[#6B665F] mt-0.5">Engineers with merged code or commits</p>
            </div>

            <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
              <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
                <Clock className="w-4 h-4" />
                <span className="text-[10px] font-mono uppercase">Review Turnaround</span>
              </div>
              <p className="text-xl font-bold font-mono text-[#111111]">
                {velocityData ? `${velocityData.review_turnaround_hrs} hrs` : "4.2 hrs"}
              </p>
              <p className="text-[11px] text-emerald-700 mt-0.5 font-medium">Average time from open to merge</p>
            </div>

            <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
              <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
                <Award className="w-4 h-4" />
                <span className="text-[10px] font-mono uppercase">First-Timer Retention</span>
              </div>
              <p className="text-xl font-bold font-mono text-[#111111]">
                {velocityData ? `${velocityData.first_timer_retention_pct}%` : "68%"}
              </p>
              <p className="text-[11px] text-[#6B665F] mt-0.5">Repeat contributors who returned</p>
            </div>

            <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
              <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
                <TrendingUp className="w-4 h-4" />
                <span className="text-[10px] font-mono uppercase">Monthly Velocity</span>
              </div>
              <p className="text-xl font-bold font-mono text-[#111111]">
                {velocityData && velocityData.monthly_velocity_pct >= 0
                  ? `+${velocityData.monthly_velocity_pct}%`
                  : `${velocityData?.monthly_velocity_pct ?? "+20%"}`}
              </p>
              <p className="text-[11px] text-emerald-700 mt-0.5 font-medium">Month-over-month contribution throughput</p>
            </div>
          </div>

          <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-xs">
            <h3 className="text-sm font-semibold text-[#111111] mb-1">
              Monthly Contribution Velocity
            </h3>
            <p className="text-xs text-[#6B665F] mb-6">
              Track commits, merged pull requests, and review comments over the last two quarters.
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={velocityData?.monthly_breakdown || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E8DECF" vertical={false} />
                  <XAxis dataKey="month" stroke="#6B665F" fontSize={11} tickLine={false} />
                  <YAxis stroke="#6B665F" fontSize={11} tickLine={false} axisLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#FFFFFF",
                      borderColor: "#E8DECF",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="commits" fill="#111111" radius={[4, 4, 0, 0]} name="Commits" />
                  <Bar dataKey="prs" fill="#8884d8" radius={[4, 4, 0, 0]} name="Pull Requests" />
                  <Bar dataKey="reviews" fill="#6B665F" radius={[4, 4, 0, 0]} name="Reviews" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
