"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Network,
  FileCode,
  Code2,
  GitCommit,
  GitPullRequest,
  AlertCircle,
  Search,
  ArrowRight,
  Share2,
  ChevronRight,
  CornerDownRight,
  Database,
} from "lucide-react";
import { fetchRepositoryProvenance } from "@/lib/api";
import { ProvenanceGraphData, ProvenanceNode } from "@/lib/types";

interface ProvenanceGraphViewProps {
  repositoryId?: string;
}

type EntityFilter = "all" | "file" | "symbol" | "commit" | "pull_request" | "issue";

export function ProvenanceGraphView({ repositoryId }: ProvenanceGraphViewProps) {
  const [data, setData] = useState<ProvenanceGraphData | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedType, setSelectedType] = useState<EntityFilter>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  useEffect(() => {
    if (!repositoryId) return;

    let mounted = true;
    setLoading(true);
    setError(null);

    fetchRepositoryProvenance(repositoryId)
      .then((res: ProvenanceGraphData) => {
        if (!mounted) return;
        setData(res);
        if (res.nodes && res.nodes.length > 0) {
          setSelectedNodeId(res.nodes[0].id);
        }
      })
      .catch((err) => {
        if (!mounted) return;
        console.error("Failed to load provenance graph:", err);
        setError("Unable to load repository provenance graph. Please check if the repository is indexed.");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });

    return () => {
      mounted = false;
    };
  }, [repositoryId]);

  // Derived counts
  const counts = useMemo(() => {
    if (!data?.nodes) {
      return { all: 0, file: 0, symbol: 0, commit: 0, pull_request: 0, issue: 0 };
    }
    const c = { all: data.nodes.length, file: 0, symbol: 0, commit: 0, pull_request: 0, issue: 0 };
    for (const node of data.nodes) {
      if (node.type in c) {
        c[node.type as keyof typeof c]++;
      }
    }
    return c;
  }, [data]);

  // Filtered nodes
  const filteredNodes = useMemo(() => {
    if (!data?.nodes) return [];
    return data.nodes.filter((node) => {
      if (selectedType !== "all" && node.type !== selectedType) {
        return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesLabel = node.label?.toLowerCase().includes(q);
        const matchesPath = node.path?.toLowerCase().includes(q);
        const matchesName = node.name?.toLowerCase().includes(q);
        const matchesSha = node.sha?.toLowerCase().includes(q);
        const matchesMsg = node.message?.toLowerCase().includes(q);
        const matchesTitle = node.title?.toLowerCase().includes(q);
        const matchesAuthor = node.author?.toLowerCase().includes(q);
        if (!matchesLabel && !matchesPath && !matchesName && !matchesSha && !matchesMsg && !matchesTitle && !matchesAuthor) {
          return false;
        }
      }
      return true;
    });
  }, [data, selectedType, searchQuery]);

  // Selected node object
  const selectedNode = useMemo(() => {
    if (!data?.nodes || !selectedNodeId) return null;
    return data.nodes.find((n) => n.id === selectedNodeId) || null;
  }, [data, selectedNodeId]);

  // Node relationships (inbound & outbound)
  const relationships = useMemo(() => {
    if (!data?.edges || !selectedNodeId) {
      return { outgoing: [], incoming: [] };
    }
    const outgoing = data.edges.filter((e) => e.source === selectedNodeId || e.source_id === selectedNodeId);
    const incoming = data.edges.filter((e) => e.target === selectedNodeId || e.target_id === selectedNodeId);
    return { outgoing, incoming };
  }, [data, selectedNodeId]);

  // Map of node ID to node object for fast lookup in relationships
  const nodeMap = useMemo(() => {
    const map = new Map<string, ProvenanceNode>();
    if (data?.nodes) {
      for (const n of data.nodes) {
        map.set(n.id, n);
      }
    }
    return map;
  }, [data]);

  const getNodeIcon = (type: string) => {
    switch (type) {
      case "file":
        return <FileCode className="w-4 h-4 text-[#2563EB]" />;
      case "symbol":
        return <Code2 className="w-4 h-4 text-[#7C3AED]" />;
      case "commit":
        return <GitCommit className="w-4 h-4 text-[#059669]" />;
      case "pull_request":
        return <GitPullRequest className="w-4 h-4 text-[#D97706]" />;
      case "issue":
        return <AlertCircle className="w-4 h-4 text-[#DC2626]" />;
      default:
        return <Network className="w-4 h-4 text-[#6B665F]" />;
    }
  };

  const getNodeBadgeClass = (type: string) => {
    switch (type) {
      case "file":
        return "bg-blue-100 text-blue-800 border-blue-200";
      case "symbol":
        return "bg-purple-100 text-purple-800 border-purple-200";
      case "commit":
        return "bg-emerald-100 text-emerald-800 border-emerald-200";
      case "pull_request":
        return "bg-amber-100 text-amber-800 border-amber-200";
      case "issue":
        return "bg-rose-100 text-rose-800 border-rose-200";
      default:
        return "bg-stone-100 text-stone-800 border-stone-200";
    }
  };

  if (!repositoryId) {
    return (
      <div className="h-[calc(100vh-3.5rem)] flex items-center justify-center bg-[#F5EFE4] p-6">
        <div className="max-w-md text-center bg-[#ECE5D8] border border-[#DDD5C7] rounded-2xl p-8">
          <Database className="w-10 h-10 mx-auto mb-3 text-[#6B665F]" />
          <h2 className="text-base font-serif font-semibold text-[#111111]">No Repository Selected</h2>
          <p className="mt-2 text-xs text-[#6B665F]">
            Select or index an active repository to inspect its dynamic provenance graph.
          </p>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="h-[calc(100vh-3.5rem)] flex items-center justify-center bg-[#F5EFE4] p-6">
        <div className="text-center">
          <div className="w-8 h-8 border-2 border-[#111111] border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-xs text-[#6B665F] font-mono">Fetching provenance relationships from database...</p>
        </div>
      </div>
    );
  }

  if (error || !data || data.nodes.length === 0) {
    return (
      <div className="h-[calc(100vh-3.5rem)] flex items-center justify-center bg-[#F5EFE4] p-6">
        <div className="max-w-md text-center bg-[#ECE5D8] border border-[#DDD5C7] rounded-2xl p-8">
          <Network className="w-10 h-10 mx-auto mb-4 text-[#6B665F]" />
          <h2 className="text-sm font-semibold text-[#111111]">
            {error || "No provenance graph data found"}
          </h2>
          <p className="mt-2 text-xs text-[#6B665F]">
            Run repository ingestion to build cross-references between issues, commits, pull requests, files, and AST symbols.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col bg-[#F5EFE4] overflow-hidden">
      {/* Top Header & Metrics Bar */}
      <div className="border-b border-[#DDD5C7] bg-[#ECE5D8]/80 backdrop-blur px-6 py-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Network className="w-5 h-5 text-[#111111]" />
              <h1 className="text-lg font-serif font-bold text-[#111111]">Dynamic Provenance Graph</h1>
              <span className="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-mono font-medium bg-emerald-100 text-emerald-800 border border-emerald-200">
                Live DB Sync
              </span>
            </div>
            <p className="text-xs text-[#6B665F] mt-0.5">
              Knowledge graph linking commits, pull requests, files, AST symbols, and issues.
            </p>
          </div>

          {/* Quick Metrics */}
          <div className="flex items-center gap-3 overflow-x-auto pb-1 sm:pb-0">
            <div className="bg-[#F5EFE4] border border-[#DDD5C7] px-3 py-1.5 rounded-lg text-center min-w-[72px]">
              <div className="text-xs font-mono font-bold text-[#111111]">{data.stats.nodes_count}</div>
              <div className="text-[10px] text-[#6B665F]">Nodes</div>
            </div>
            <div className="bg-[#F5EFE4] border border-[#DDD5C7] px-3 py-1.5 rounded-lg text-center min-w-[72px]">
              <div className="text-xs font-mono font-bold text-[#111111]">{data.stats.edges_count}</div>
              <div className="text-[10px] text-[#6B665F]">Edges</div>
            </div>
            <div className="bg-[#F5EFE4] border border-[#DDD5C7] px-3 py-1.5 rounded-lg text-center min-w-[72px]">
              <div className="text-xs font-mono font-bold text-[#2563EB]">{counts.file}</div>
              <div className="text-[10px] text-[#6B665F]">Files</div>
            </div>
            <div className="bg-[#F5EFE4] border border-[#DDD5C7] px-3 py-1.5 rounded-lg text-center min-w-[72px]">
              <div className="text-xs font-mono font-bold text-[#7C3AED]">{counts.symbol}</div>
              <div className="text-[10px] text-[#6B665F]">Symbols</div>
            </div>
            <div className="bg-[#F5EFE4] border border-[#DDD5C7] px-3 py-1.5 rounded-lg text-center min-w-[72px]">
              <div className="text-xs font-mono font-bold text-[#059669]">{counts.commit}</div>
              <div className="text-[10px] text-[#6B665F]">Commits</div>
            </div>
            <div className="bg-[#F5EFE4] border border-[#DDD5C7] px-3 py-1.5 rounded-lg text-center min-w-[72px]">
              <div className="text-xs font-mono font-bold text-[#D97706]">{counts.pull_request}</div>
              <div className="text-[10px] text-[#6B665F]">PRs</div>
            </div>
          </div>
        </div>

        {/* Filter Bar */}
        <div className="mt-4 flex flex-col md:flex-row items-center justify-between gap-3">
          {/* Entity Filter Pills */}
          <div className="flex items-center gap-1.5 overflow-x-auto w-full md:w-auto pb-1 md:pb-0">
            {(
              [
                { id: "all", label: "All Entities", count: counts.all },
                { id: "file", label: "Files", count: counts.file },
                { id: "symbol", label: "Symbols", count: counts.symbol },
                { id: "commit", label: "Commits", count: counts.commit },
                { id: "pull_request", label: "PRs", count: counts.pull_request },
                { id: "issue", label: "Issues", count: counts.issue },
              ] as const
            ).map((filter) => {
              const active = selectedType === filter.id;
              return (
                <button
                  key={filter.id}
                  onClick={() => setSelectedType(filter.id)}
                  className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors border whitespace-nowrap flex items-center gap-1.5 ${
                    active
                      ? "bg-[#111111] text-[#F5EFE4] border-[#111111]"
                      : "bg-[#F5EFE4] text-[#6B665F] hover:text-[#111111] border-[#DDD5C7]"
                  }`}
                >
                  <span>{filter.label}</span>
                  <span
                    className={`text-[10px] px-1.5 py-0.2 rounded-full ${
                      active ? "bg-white/20 text-white" : "bg-[#ECE5D8] text-[#6B665F]"
                    }`}
                  >
                    {filter.count}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Search Input */}
          <div className="relative w-full md:w-72">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-[#6B665F]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search graph nodes..."
              className="w-full pl-8 pr-3 py-1.5 rounded-lg text-xs bg-[#F5EFE4] border border-[#DDD5C7] text-[#111111] placeholder-[#6B665F]/60 focus:outline-none focus:border-[#111111]"
            />
          </div>
        </div>
      </div>

      {/* Main Two-Column Graph Inspector */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Column: Node Explorer */}
        <div className="w-full md:w-1/2 lg:w-5/12 border-r border-[#DDD5C7] overflow-y-auto bg-[#F5EFE4] p-4 divide-y divide-[#DDD5C7]/50">
          <div className="text-[11px] font-mono text-[#6B665F] mb-2 flex items-center justify-between">
            <span>SHOWING {filteredNodes.length} OF {data.nodes.length} NODES</span>
            {searchQuery && (
              <button
                onClick={() => setSearchQuery("")}
                className="text-[10px] hover:text-[#111111] underline"
              >
                Clear Search
              </button>
            )}
          </div>

          <div className="space-y-2 pt-2">
            {filteredNodes.length === 0 ? (
              <div className="text-center py-12 text-[#6B665F] text-xs">
                No graph entities match the current search or filter.
              </div>
            ) : (
              filteredNodes.map((node) => {
                const isSelected = node.id === selectedNodeId;
                return (
                  <div
                    key={node.id}
                    onClick={() => setSelectedNodeId(node.id)}
                    className={`p-3 rounded-xl cursor-pointer transition-all border ${
                      isSelected
                        ? "bg-[#ECE5D8] border-[#111111] shadow-sm ring-1 ring-[#111111]/10"
                        : "bg-white/70 hover:bg-[#ECE5D8]/60 border-[#DDD5C7]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <div className="p-1.5 rounded-lg bg-[#F5EFE4] border border-[#DDD5C7]">
                          {getNodeIcon(node.type)}
                        </div>
                        <div className="min-w-0">
                          <div className="text-xs font-semibold text-[#111111] truncate">
                            {node.label || node.name || node.path || node.sha}
                          </div>
                          <div className="text-[11px] text-[#6B665F] truncate font-mono">
                            {node.type === "symbol" && `${node.symbol_type || "symbol"} ${node.signature ? `• ${node.signature}` : ""}`}
                            {node.type === "file" && `${node.language || "source"} • ${node.path}`}
                            {node.type === "commit" && `${node.author || "author"} • ${node.sha?.slice(0, 7)}`}
                            {node.type === "pull_request" && `PR #${node.number} • ${node.state}`}
                            {node.type === "issue" && `Issue #${node.number} • ${node.state}`}
                          </div>
                        </div>
                      </div>

                      <span
                        className={`text-[10px] font-mono px-2 py-0.5 rounded border uppercase ${getNodeBadgeClass(
                          node.type
                        )}`}
                      >
                        {node.type}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right Column: Node Inspector & Relationship Map */}
        <div className="hidden md:flex flex-1 flex-col overflow-y-auto bg-[#ECE5D8]/40 p-6">
          {selectedNode ? (
            <div className="max-w-2xl w-full space-y-6">
              {/* Selected Node Card */}
              <div className="bg-[#ECE5D8] border border-[#DDD5C7] rounded-2xl p-6 shadow-sm">
                <div className="flex items-center justify-between gap-2 border-b border-[#DDD5C7] pb-4 mb-4">
                  <div className="flex items-center gap-2">
                    <div className="p-2 rounded-xl bg-[#F5EFE4] border border-[#DDD5C7]">
                      {getNodeIcon(selectedNode.type)}
                    </div>
                    <div>
                      <span
                        className={`text-[10px] font-mono px-2 py-0.5 rounded border uppercase ${getNodeBadgeClass(
                          selectedNode.type
                        )}`}
                      >
                        {selectedNode.type}
                      </span>
                      <h2 className="text-base font-serif font-bold text-[#111111] mt-1">
                        {selectedNode.label || selectedNode.name || selectedNode.path}
                      </h2>
                    </div>
                  </div>
                </div>

                {/* Node Metadata Attributes */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                    <div className="text-[10px] text-[#6B665F] uppercase font-mono">Entity ID</div>
                    <div className="font-mono text-[#111111] text-[11px] truncate mt-0.5">
                      {selectedNode.id}
                    </div>
                  </div>

                  {selectedNode.path && (
                    <div className="bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      <div className="text-[10px] text-[#6B665F] uppercase font-mono">File Path</div>
                      <div className="font-mono text-[#111111] text-[11px] truncate mt-0.5">
                        {selectedNode.path}
                      </div>
                    </div>
                  )}

                  {selectedNode.symbol_type && (
                    <div className="bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      <div className="text-[10px] text-[#6B665F] uppercase font-mono">Symbol Type</div>
                      <div className="font-mono text-[#111111] text-[11px] mt-0.5">
                        {selectedNode.symbol_type}
                      </div>
                    </div>
                  )}

                  {selectedNode.start_line !== undefined && (
                    <div className="bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      <div className="text-[10px] text-[#6B665F] uppercase font-mono">Line Range</div>
                      <div className="font-mono text-[#111111] text-[11px] mt-0.5">
                        L{selectedNode.start_line} - L{selectedNode.end_line}
                      </div>
                    </div>
                  )}

                  {selectedNode.sha && (
                    <div className="bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      <div className="text-[10px] text-[#6B665F] uppercase font-mono">Commit SHA</div>
                      <div className="font-mono text-[#111111] text-[11px] mt-0.5">
                        {selectedNode.sha}
                      </div>
                    </div>
                  )}

                  {selectedNode.author && (
                    <div className="bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      <div className="text-[10px] text-[#6B665F] uppercase font-mono">Author</div>
                      <div className="text-[#111111] text-[11px] mt-0.5">
                        {selectedNode.author}
                      </div>
                    </div>
                  )}

                  {selectedNode.state && (
                    <div className="bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      <div className="text-[10px] text-[#6B665F] uppercase font-mono">State</div>
                      <div className="text-[#111111] text-[11px] mt-0.5 capitalize">
                        {selectedNode.state}
                      </div>
                    </div>
                  )}
                </div>

                {selectedNode.message && (
                  <div className="mt-3 bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                    <div className="text-[10px] text-[#6B665F] uppercase font-mono mb-1">Commit Message</div>
                    <pre className="text-xs font-mono text-[#111111] whitespace-pre-wrap">
                      {selectedNode.message}
                    </pre>
                  </div>
                )}
              </div>

              {/* Provenance Edge Relationships */}
              <div className="bg-[#ECE5D8] border border-[#DDD5C7] rounded-2xl p-6 shadow-sm space-y-5">
                <div className="flex items-center justify-between border-b border-[#DDD5C7] pb-3">
                  <div className="flex items-center gap-2">
                    <Share2 className="w-4 h-4 text-[#111111]" />
                    <h3 className="text-sm font-semibold text-[#111111]">Graph Relationships</h3>
                  </div>
                  <span className="text-xs font-mono text-[#6B665F]">
                    {relationships.outgoing.length + relationships.incoming.length} Connected Edges
                  </span>
                </div>

                {/* Outgoing Edges */}
                <div>
                  <div className="text-xs font-mono text-[#6B665F] uppercase mb-2 flex items-center gap-1.5">
                    <ArrowRight className="w-3.5 h-3.5 text-[#111111]" />
                    <span>Outbound Relationships ({relationships.outgoing.length})</span>
                  </div>
                  {relationships.outgoing.length === 0 ? (
                    <div className="text-xs text-[#6B665F] italic bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      No outgoing edges recorded for this node.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {relationships.outgoing.map((edge) => {
                        const targetNode = nodeMap.get(edge.target || edge.target_id || "");
                        return (
                          <div
                            key={edge.id}
                            onClick={() => {
                              if (targetNode) setSelectedNodeId(targetNode.id);
                            }}
                            className="bg-[#F5EFE4] hover:bg-white p-3 rounded-xl border border-[#DDD5C7] cursor-pointer transition-all flex items-center justify-between gap-3 group"
                          >
                            <div className="flex items-center gap-2 min-w-0">
                              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-stone-200 text-[#111111] border border-stone-300 font-bold uppercase">
                                {edge.relationship_type || edge.label}
                              </span>
                              <ChevronRight className="w-3.5 h-3.5 text-[#6B665F]" />
                              {targetNode && getNodeIcon(targetNode.type)}
                              <span className="text-xs font-medium text-[#111111] truncate">
                                {targetNode ? targetNode.label || targetNode.name || targetNode.path : edge.target}
                              </span>
                            </div>
                            <span className="text-[10px] font-mono text-[#6B665F] group-hover:text-[#111111] flex items-center gap-1">
                              View <ArrowRight className="w-3 h-3" />
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Incoming Edges */}
                <div>
                  <div className="text-xs font-mono text-[#6B665F] uppercase mb-2 flex items-center gap-1.5">
                    <CornerDownRight className="w-3.5 h-3.5 text-[#111111]" />
                    <span>Inbound Relationships ({relationships.incoming.length})</span>
                  </div>
                  {relationships.incoming.length === 0 ? (
                    <div className="text-xs text-[#6B665F] italic bg-[#F5EFE4] p-3 rounded-lg border border-[#DDD5C7]">
                      No incoming edges recorded for this node.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {relationships.incoming.map((edge) => {
                        const sourceNode = nodeMap.get(edge.source || edge.source_id || "");
                        return (
                          <div
                            key={edge.id}
                            onClick={() => {
                              if (sourceNode) setSelectedNodeId(sourceNode.id);
                            }}
                            className="bg-[#F5EFE4] hover:bg-white p-3 rounded-xl border border-[#DDD5C7] cursor-pointer transition-all flex items-center justify-between gap-3 group"
                          >
                            <div className="flex items-center gap-2 min-w-0">
                              {sourceNode && getNodeIcon(sourceNode.type)}
                              <span className="text-xs font-medium text-[#111111] truncate">
                                {sourceNode ? sourceNode.label || sourceNode.name || sourceNode.path : edge.source}
                              </span>
                              <ChevronRight className="w-3.5 h-3.5 text-[#6B665F]" />
                              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-stone-200 text-[#111111] border border-stone-300 font-bold uppercase">
                                {edge.relationship_type || edge.label}
                              </span>
                            </div>
                            <span className="text-[10px] font-mono text-[#6B665F] group-hover:text-[#111111] flex items-center gap-1">
                              View <ArrowRight className="w-3 h-3" />
                            </span>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="h-full flex items-center justify-center text-center p-8">
              <div className="max-w-md">
                <Network className="w-10 h-10 mx-auto mb-3 text-[#6B665F]" />
                <h3 className="text-sm font-semibold text-[#111111]">Select a Node to Inspect</h3>
                <p className="text-xs text-[#6B665F] mt-1">
                  Click any entity on the left to inspect its complete AST line ranges, commit metadata, and bidirectional provenance graph edges.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
