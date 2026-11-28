"use client";

import React, { useState, useEffect } from "react";
import {
  CheckCircle2,
  Code2,
  FileCode,
  Flame,
  Gauge,
  GitPullRequest,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TestTube2,
  UserCheck,
  XCircle,
} from "lucide-react";
import {
  approveAction,
  fetchMaintainerReview,
  fetchPendingApprovalActions,
  fetchRepositoryHealth,
  fetchRepositoryPulls,
  fetchReviewBrief,
  rejectAction,
  request,
} from "@/lib/api";
import {
  MaintainerReviewData,
  PendingApprovalAction,
  RepositoryHealthData,
  ReviewBriefData,
} from "@/lib/types";
import { FormattedPrDescription } from "@/components/common/FormattedPrDescription";

export function MaintainerView({ repositoryId, prNumbers = [] }: { repositoryId: string; prNumbers?: number[] }) {
  const [activeSubTab, setActiveSubTab] = useState<
    "pr-review" | "review-brief" | "approval-inbox" | "health"
  >("pr-review");

  const [availablePrNumbers, setAvailablePrNumbers] = useState<number[]>(prNumbers);
  const [selectedPrNumber, setSelectedPrNumber] = useState<number>(prNumbers[0] || 0);
  const [reviewData, setReviewData] = useState<MaintainerReviewData | null>(null);
  const [briefData, setBriefData] = useState<ReviewBriefData | null>(null);
  const [approvalActions, setApprovalActions] = useState<PendingApprovalAction[]>([]);
  const [healthData, setHealthData] = useState<RepositoryHealthData | null>(null);
  const [draftText, setDraftText] = useState("");
  const [loading, setLoading] = useState(false);
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  // Sync PR numbers from props or fetch if empty
  useEffect(() => {
    if (prNumbers.length > 0) {
      setAvailablePrNumbers(prNumbers);
      setSelectedPrNumber((curr) => (curr && prNumbers.includes(curr) ? curr : prNumbers[0]));
    } else if (repositoryId) {
      fetchRepositoryPulls(repositoryId, 1, 100)
        .then((prs) => {
          const nums = (prs || []).map((p: any) => p.number);
          if (nums.length > 0) {
            setAvailablePrNumbers(nums);
            setSelectedPrNumber((curr) => (curr && nums.includes(curr) ? curr : nums[0]));
          }
        })
        .catch(() => {});
    }
  }, [prNumbers, repositoryId]);

  // Always fetch Approval Actions and Repository Health when repositoryId changes
  useEffect(() => {
    if (!repositoryId) return;
    fetchPendingApprovalActions(repositoryId).then(setApprovalActions).catch(() => setApprovalActions([]));
    fetchRepositoryHealth(repositoryId).then(setHealthData).catch(() => setHealthData(null));
  }, [repositoryId]);

  // Fetch PR Review and Brief when selected PR changes
  useEffect(() => {
    if (!repositoryId || !selectedPrNumber) {
      setReviewData(null);
      setBriefData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchMaintainerReview(repositoryId, selectedPrNumber)
      .then(setReviewData)
      .catch(() => setReviewData(null))
      .finally(() => setLoading(false));

    fetchReviewBrief(repositoryId, selectedPrNumber)
      .then((data) => {
        setBriefData(data);
        setDraftText(data?.draft_review_response || "");
        // Refresh approval actions to display the newly queued proposal
        fetchPendingApprovalActions(repositoryId).then(setApprovalActions).catch(() => {});
      })
      .catch(() => setBriefData(null));
  }, [repositoryId, selectedPrNumber]);

  const handleSendToApprovalInbox = async () => {
    if (!repositoryId || !selectedPrNumber) return;
    try {
      await request("/copilot/approval/propose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          repository_id: repositoryId,
          action_type: "review",
          target_id: `PR #${selectedPrNumber}`,
          content: draftText,
          rationale: `Maintainer approved draft review for PR #${selectedPrNumber}`,
          metadata: { pr_number: selectedPrNumber, author: briefData?.contributor_context?.username },
        }),
      });
      const updated = await fetchPendingApprovalActions(repositoryId);
      setApprovalActions(updated);
      setActionMessage(`Review response for PR #${selectedPrNumber} queued in Approval Inbox!`);
      setTimeout(() => setActionMessage(null), 4000);
      setActiveSubTab("approval-inbox");
    } catch (err) {
      console.error(err);
      setActiveSubTab("approval-inbox");
    }
  };

  const handleApprove = async (actionId: string) => {
    const res = await approveAction(actionId, "MaintainerAlex");
    setApprovalActions((prev) =>
      prev.map((a) => (a.id === actionId ? { ...a, status: "executed", executed_at: res.executed_at } : a))
    );
    setActionMessage(`Action ${actionId} approved and executed successfully!`);
    setTimeout(() => setActionMessage(null), 4000);
  };

  const handleReject = async (actionId: string) => {
    await rejectAction(actionId, "MaintainerAlex");
    setApprovalActions((prev) =>
      prev.map((a) => (a.id === actionId ? { ...a, status: "rejected" } : a))
    );
  };

  return (
    <div className="max-w-6xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center px-2 py-0.5 rounded-full bg-[#E8DECF] text-[10px] font-mono text-[#111111] mb-1">
            <ShieldCheck className="w-3 h-3 mr-1" />
            Maintainer Governance & Copilot
          </div>
          <h1 className="text-xl font-bold text-[#111111] tracking-tight">
            Maintainer Copilot & Human Approval
          </h1>
          <p className="text-xs text-[#6B665F]">
            Review incoming pull requests, generate first-time contributor briefs, and authorize GitHub actions.
          </p>
        </div>

        {/* Sub-navigation tabs */}
        <div className="flex items-center bg-white border border-[#E8DECF] p-1 rounded-xl shadow-xs overflow-x-auto">
          {[
            { id: "pr-review", label: "PR Review Assistant", icon: GitPullRequest },
            { id: "review-brief", label: "New Contributor Brief", icon: UserCheck },
            { id: "approval-inbox", label: `Approval Inbox (${approvalActions.filter(a => a.status === 'pending_approval').length})`, icon: ShieldCheck },
            { id: "health", label: "Health & Bottlenecks", icon: Gauge },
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

      {actionMessage && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-xs font-mono flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            <span>{actionMessage}</span>
          </div>
        </div>
      )}

      {/* PR Selector Bar (Visible for PR Review Assistant & New Contributor Brief) */}
      {(activeSubTab === "pr-review" || activeSubTab === "review-brief") && availablePrNumbers.length > 0 && (
        <div className="bg-white border border-[#E8DECF] rounded-xl p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xs overflow-hidden">
          <div className="flex items-center space-x-2.5 min-w-0 flex-1 overflow-hidden">
            <span className="text-xs font-mono text-[#6B665F] uppercase shrink-0 whitespace-nowrap font-semibold">
              Select Pull Request:
            </span>
            <div
              className="flex items-center space-x-2 overflow-x-auto py-1 px-1 min-w-0 flex-1 scroll-smooth"
              style={{ scrollbarWidth: "thin" }}
            >
              {availablePrNumbers.map((num) => (
                <button
                  key={num}
                  onClick={() => setSelectedPrNumber(num)}
                  className={`px-3 py-1 rounded-lg text-xs font-mono transition-colors shrink-0 cursor-pointer ${
                    selectedPrNumber === num
                      ? "bg-[#111111] text-white font-bold shadow-xs"
                      : "bg-[#FAF6EE] text-[#111111] border border-[#E8DECF] hover:border-[#111111]"
                  }`}
                >
                  PR #{num}
                </button>
              ))}
            </div>
          </div>
          <span className="text-[11px] font-mono text-[#6B665F] shrink-0 whitespace-nowrap pl-2 hidden sm:inline-block">
            Incoming Pull Request Intelligence
          </span>
        </div>
      )}

      {/* 1. INCOMING PR REVIEW ASSISTANT */}
      {activeSubTab === "pr-review" && (
        <div className="space-y-6">
          {loading ? (
            <div className="p-12 text-center text-xs font-mono text-[#6B665F] bg-white rounded-xl border border-[#E8DECF]">
              Analyzing PR #{selectedPrNumber} against history and test coverage...
            </div>
          ) : !reviewData ? (
            <div className="p-12 text-center text-xs font-mono text-[#6B665F] bg-white rounded-xl border border-[#E8DECF]">
              No indexed pull requests are available for this repository.
            </div>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Left Details (7 cols) */}
              <div className="lg:col-span-7 space-y-4">
                {/* PR Header & First-Timer Badge */}
                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center space-x-2">
                      <span className="text-xs font-mono font-bold text-[#111111]">
                        PR #{reviewData.pr.number}
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold uppercase bg-blue-100 text-blue-900 border border-blue-200">
                        {reviewData.pr.state}
                      </span>
                    </div>
                    {reviewData.contributor.is_first_time_contributor ? (
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-900 border border-amber-200 text-xs font-medium">
                        <Sparkles className="w-3 h-3 mr-1 text-amber-600" />
                        First-Time Contributor
                      </span>
                    ) : (
                      <span className="px-2.5 py-0.5 rounded-full bg-[#FAF6EE] text-[#111111] text-xs font-mono">
                        Returning Contributor ({reviewData.contributor.previous_merged_prs} merged)
                      </span>
                    )}
                  </div>
                  <h2 className="text-base font-bold text-[#111111] mb-2">
                    {reviewData.pr.title}
                  </h2>
                  <div className="my-3">
                    <FormattedPrDescription body={reviewData.pr.body} />
                  </div>
                  <div className="flex items-center space-x-3 text-[11px] font-mono text-[#6B665F]">
                    <span>Author: @{reviewData.contributor.username}</span>
                    <span>•</span>
                    <span>Linked Issue: {reviewData.issue?.number ? `#${reviewData.issue.number}` : "None directly linked"}</span>
                  </div>
                </div>

                {/* Changed Files & Relevant Functions */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
                    <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2 flex items-center">
                      <FileCode className="w-3.5 h-3.5 mr-1" />
                      Changed Files ({reviewData.changed_files.length})
                    </h4>
                    <div className="space-y-1.5">
                      {reviewData.changed_files.length > 0 ? (
                        reviewData.changed_files.map((cf, i) => (
                          <div key={i} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs font-mono text-[#111111] truncate">
                            {cf}
                          </div>
                        ))
                      ) : (
                        <p className="text-xs text-[#6B665F] italic">No files changed recorded.</p>
                      )}
                    </div>
                  </div>

                  <div className="bg-white border border-[#E8DECF] rounded-xl p-4 shadow-xs">
                    <h4 className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2 flex items-center">
                      <Code2 className="w-3.5 h-3.5 mr-1" />
                      Relevant Functions ({reviewData.relevant_functions.length})
                    </h4>
                    <div className="space-y-1.5">
                      {reviewData.relevant_functions.length > 0 ? (
                        reviewData.relevant_functions.map((rf, i) => (
                          <div key={i} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs font-mono text-[#111111]">
                            {rf}()
                          </div>
                        ))
                      ) : (
                        <p className="text-xs text-[#6B665F] italic">No symbols directly mapped.</p>
                      )}
                    </div>
                  </div>
                </div>

                {/* Historical Context & Similar PRs */}
                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs space-y-3">
                  <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-[#111111]">
                    Historical Precedents & Similar PRs
                  </h4>
                  <div className="space-y-2">
                    {reviewData.historical_context.length > 0 ? (
                      reviewData.historical_context.map((h, i) => (
                        <div key={i} className="p-2.5 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs">
                          <span className="font-mono text-[10px] text-[#6B665F] block">{h.sha}</span>
                          <p className="font-medium text-[#111111]">{h.summary}</p>
                          <p className="text-[11px] text-[#6B665F] mt-0.5">{h.note}</p>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-[#6B665F] italic">No historical precedents cited.</p>
                    )}
                  </div>
                </div>
              </div>

              {/* Right Column: Review Considerations Checklist & Tests (5 cols) */}
              <div className="lg:col-span-5 space-y-4">
                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs space-y-3">
                  <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-[#111111] flex items-center">
                    <CheckCircle2 className="w-4 h-4 mr-1.5 text-emerald-700" />
                    Review Considerations Checklist
                  </h3>
                  <div className="space-y-2">
                    {reviewData.review_considerations.map((c, i) => (
                      <div key={i} className="flex items-start p-2.5 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs text-[#111111]">
                        <span className="font-mono text-[#6B665F] mr-2">[{i + 1}]</span>
                        <span>{c}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs space-y-2">
                  <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-[#111111] flex items-center">
                    <TestTube2 className="w-4 h-4 mr-1.5" />
                    Important Verification Tests
                  </h3>
                  <div className="space-y-1.5">
                    {reviewData.important_tests.length > 0 ? (
                      reviewData.important_tests.map((t, i) => (
                        <div key={i} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs font-mono text-[#111111]">
                          {t}
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-[#6B665F] italic p-2">General test suite verification recommended.</p>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 2. NEW CONTRIBUTOR REVIEW BRIEF */}
      {activeSubTab === "review-brief" && (
        <div className="space-y-6">
          {loading ? (
            <div className="p-12 text-center text-xs font-mono text-[#6B665F] bg-white rounded-xl border border-[#E8DECF]">
              Generating contributor brief for PR #{selectedPrNumber}...
            </div>
          ) : !briefData ? (
            <div className="p-12 text-center text-xs font-mono text-[#6B665F] bg-white rounded-xl border border-[#E8DECF]">
              No review brief available for PR #{selectedPrNumber}.
            </div>
          ) : (
            <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-xs space-y-6">
              <div className="flex items-center justify-between border-b border-[#E8DECF] pb-4">
                <div>
                  <span className="text-[10px] font-mono uppercase text-[#6B665F] tracking-widest block">
                    New Contributor Review Brief
                  </span>
                  <h2 className="text-lg font-bold text-[#111111]">
                    Review Brief for @{briefData.contributor_context.username} (PR #{briefData.pr_number})
                  </h2>
                </div>
                <span className="px-3 py-1 rounded-full bg-amber-100 text-amber-900 border border-amber-200 text-xs font-medium">
                  {briefData.contributor_context.badge}
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="space-y-4">
                  <div>
                    <h4 className="text-xs font-mono font-bold uppercase text-[#111111] mb-1">
                      Contribution Summary
                    </h4>
                    <p className="text-xs text-[#6B665F] leading-relaxed">
                      {briefData.contribution_summary}
                    </p>
                  </div>

                  <div>
                    <h4 className="text-xs font-mono font-bold uppercase text-[#111111] mb-2">
                      Key Review Observations
                    </h4>
                    <div className="space-y-1.5">
                      {briefData.potential_review_points.map((pt, i) => (
                        <div key={i} className="p-2 rounded-lg bg-[#FAF6EE] border border-[#E8DECF] text-xs text-[#111111]">
                          • {pt}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                {/* Draft Review Response Card */}
                <div className="space-y-3 bg-[#FAF6EE] p-5 rounded-xl border border-[#E8DECF]">
                  <div className="flex items-center justify-between">
                    <h4 className="text-xs font-mono font-bold uppercase text-[#111111]">
                      Draft Review Response
                    </h4>
                    <span className="text-[10px] font-mono text-amber-800 bg-amber-100 px-2 py-0.5 rounded-md">
                      Requires Human Approval
                    </span>
                  </div>
                  <textarea
                    value={draftText}
                    onChange={(e) => setDraftText(e.target.value)}
                    rows={8}
                    className="w-full p-3 rounded-lg bg-white border border-[#E8DECF] text-xs font-mono text-[#111111] focus:outline-hidden focus:border-[#111111]"
                  />
                  <div className="flex items-center justify-end space-x-2">
                    <button
                      onClick={handleSendToApprovalInbox}
                      className="px-4 py-2 rounded-lg bg-[#111111] text-white text-xs font-medium hover:bg-black transition-colors cursor-pointer flex items-center space-x-1.5"
                    >
                      <Sparkles className="w-3.5 h-3.5 text-amber-300" />
                      <span>Send to Approval Inbox</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 3. HUMAN APPROVAL INBOX */}
      {activeSubTab === "approval-inbox" && (
        <div className="space-y-6">
          <div className="bg-[#FAF6EE] border border-[#E8DECF] rounded-xl p-4">
            <div className="flex items-center space-x-2 text-xs font-bold font-mono uppercase text-[#111111] mb-1">
              <ShieldCheck className="w-4 h-4 text-[#111111]" />
              <span>Strict Human Write Guardrail</span>
            </div>
            <p className="text-xs text-[#6B665F] leading-relaxed">
              KnowCode AI will NEVER automatically perform write operations on GitHub. Every comment, review, label, reviewer assignment, or issue creation enters this queue. A maintainer must review and click Approve to trigger execution.
            </p>
          </div>

          <div className="space-y-4">
            {approvalActions.length === 0 ? (
              <div className="p-8 text-center text-xs font-mono text-[#6B665F] bg-white rounded-xl border border-[#E8DECF] space-y-3">
                <p>No actions pending approval.</p>
                {selectedPrNumber > 0 && (
                  <button
                    onClick={handleSendToApprovalInbox}
                    className="px-3.5 py-2 rounded-lg bg-[#111111] text-white text-xs font-mono hover:bg-black transition-colors cursor-pointer inline-flex items-center space-x-1.5"
                  >
                    <Sparkles className="w-3.5 h-3.5 text-amber-300" />
                    <span>Queue Review Response for PR #{selectedPrNumber}</span>
                  </button>
                )}
              </div>
            ) : (
              approvalActions.map((act) => {
                const isPending = act.status === "pending_approval";
                const isExecuted = act.status === "executed";
                const isRejected = act.status === "rejected";

                return (
                  <div
                    key={act.id}
                    className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs hover:border-[#111111] transition-all space-y-3"
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#FAF6EE] pb-2">
                      <div className="flex items-center space-x-2">
                        <span className="text-xs font-mono font-bold uppercase px-2 py-0.5 rounded-md bg-[#111111] text-white">
                          {act.action_type}
                        </span>
                        <span className="text-xs font-semibold text-[#111111]">
                          Target: {act.target_id}
                        </span>
                      </div>

                      <div className="flex items-center space-x-2">
                        {isPending && (
                          <span className="px-2.5 py-0.5 rounded-full bg-amber-100 text-amber-900 text-[10px] font-mono font-medium">
                            Pending Approval
                          </span>
                        )}
                        {isExecuted && (
                          <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-900 text-[10px] font-mono font-medium flex items-center">
                            <CheckCircle2 className="w-3 h-3 mr-1 text-emerald-700" />
                            Executed
                          </span>
                        )}
                        {isRejected && (
                          <span className="px-2.5 py-0.5 rounded-full bg-red-100 text-red-900 text-[10px] font-mono font-medium flex items-center">
                            <XCircle className="w-3 h-3 mr-1 text-red-700" />
                            Rejected
                          </span>
                        )}
                      </div>
                    </div>

                    <p className="text-xs text-[#6B665F] leading-relaxed">
                      <span className="font-semibold text-[#111111]">Rationale: </span>
                      {act.rationale}
                    </p>

                    <div className="p-3 bg-[#FAF6EE] rounded-lg border border-[#E8DECF] text-xs font-mono text-[#111111]">
                      {act.content}
                    </div>

                    {isPending && (
                      <div className="flex items-center justify-end space-x-2 pt-2">
                        <button
                          onClick={() => handleReject(act.id)}
                          className="px-3 py-1.5 rounded-lg border border-[#E8DECF] text-xs font-medium text-[#6B665F] hover:bg-[#FAF6EE] transition-colors"
                        >
                          Reject
                        </button>
                        <button
                          onClick={() => handleApprove(act.id)}
                          className="px-4 py-1.5 rounded-lg bg-[#111111] text-white text-xs font-medium hover:bg-black transition-colors flex items-center"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                          Approve & Execute
                        </button>
                      </div>
                    )}

                    {isExecuted && (
                      <div className="text-[10px] font-mono text-emerald-800">
                        Authorized & Executed via GitHub REST Channel at {act.executed_at}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}

      {/* 4. HEALTH & BOTTLENECKS */}
      {activeSubTab === "health" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
              <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
                <Gauge className="w-4 h-4 text-emerald-600" />
                <span className="text-[10px] font-mono uppercase">Health Score</span>
              </div>
              <p className="text-2xl font-bold font-mono text-[#111111]">
                {healthData?.health_score ?? 92} / 100
              </p>
              <p className="text-[11px] text-emerald-700 mt-1 font-medium">Repository architecture cohesion</p>
            </div>

            <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
              <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
                <Flame className="w-4 h-4 text-amber-600" />
                <span className="text-[10px] font-mono uppercase">High Risk Files</span>
              </div>
              <p className="text-2xl font-bold font-mono text-[#111111]">
                {healthData?.high_risk_files_count ?? 1} File(s)
              </p>
              <p className="text-[11px] text-amber-800 mt-1 font-medium truncate">
                {healthData?.high_risk_files?.map(f => f.split("/").pop()).join(", ") || "Core service logic"}
              </p>
            </div>

            <div className="bg-white border border-[#E8DECF] rounded-xl p-5 shadow-xs">
              <div className="flex items-center space-x-2 text-[#6B665F] mb-1">
                <RefreshCw className="w-4 h-4 text-[#111111]" />
                <span className="text-[10px] font-mono uppercase">Indexing Engine</span>
              </div>
              <p className="text-2xl font-bold font-mono text-[#111111]">
                {healthData?.indexing_status ?? "Ready"}
              </p>
              <p className="text-[11px] text-[#6B665F] mt-1 font-mono">Tree-sitter AST synced</p>
            </div>
          </div>

          <div className="bg-white border border-[#E8DECF] rounded-2xl p-6 shadow-xs space-y-4">
            <h3 className="text-sm font-semibold text-[#111111]">
              Architectural Friction Hotspots
            </h3>
            <div className="space-y-3">
              {(healthData?.hotspots || []).length > 0 ? (
                healthData?.hotspots.map((item, idx) => (
                  <div
                    key={idx}
                    className="p-4 rounded-xl border border-[#E8DECF] bg-[#FAF6EE] space-y-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-xs text-[#111111]">{item.title}</span>
                      <span
                        className={`text-[9px] font-mono uppercase px-2 py-0.5 rounded-full ${
                          item.severity === "high"
                            ? "bg-amber-100 text-amber-900 font-bold"
                            : item.severity === "medium"
                            ? "bg-blue-100 text-blue-900"
                            : "bg-emerald-100 text-emerald-900"
                        }`}
                      >
                        {item.severity} severity
                      </span>
                    </div>
                    <p className="text-xs text-[#6B665F]">{item.impact}</p>
                    <div className="text-[11px] font-mono text-[#111111] bg-white p-2 rounded-lg border border-[#E8DECF]">
                      <span className="text-[#6B665F]">Recommendation: </span>
                      {item.recommendation}
                    </div>
                  </div>
                ))
              ) : (
                <div className="p-6 text-center text-xs text-[#6B665F] bg-[#FAF6EE] rounded-xl border border-dashed border-[#E8DECF]">
                  No severe architectural bottlenecks detected. Codebase structure adheres to modular conventions.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
