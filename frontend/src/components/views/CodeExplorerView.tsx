"use client";

import React, { useState, useEffect } from "react";
import {
  BookOpen,
  Code2,
  FileCode,
  GitPullRequest,
  Search,
  Sparkles,
  TestTube2,
  X,
  FileText,
  Layers,
  Loader2,
} from "lucide-react";
import { CodeBlock } from "@/components/common/CodeBlock";
import { FileItem, SymbolItem } from "@/lib/types";
import { fetchFileContent } from "@/lib/api";

interface CodeExplorerViewProps {
  repositoryId?: string;
  files?: FileItem[];
  symbols?: SymbolItem[];
  onInvestigateSymbol?: (symbolName: string, filePath: string) => void;
}

export function CodeExplorerView({
  repositoryId,
  files = [],
  symbols = [],
  onInvestigateSymbol,
}: CodeExplorerViewProps) {
  const [selectedFile, setSelectedFile] = useState<FileItem | null>(files && files.length > 0 ? files[0] : null);
  const [selectedSymbol, setSelectedSymbol] = useState<SymbolItem | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [symbolFilter, setSymbolFilter] = useState<string>("all");

  const [fileContent, setFileContent] = useState<string>("");
  const [isLoadingContent, setIsLoadingContent] = useState<boolean>(false);
  const [contentCache, setContentCache] = useState<Record<string, string>>({});

  // Sync selected file when files prop updates
  useEffect(() => {
    if (files && files.length > 0) {
      const initialFile = files[0];
      setSelectedFile(initialFile);
      const matching = symbols.filter((s) => s.file_path === initialFile.path);
      setSelectedSymbol(matching.length > 0 ? matching[0] : null);
    }
  }, [files]);

  // Fetch real file content when selectedFile changes
  useEffect(() => {
    if (!selectedFile || !repositoryId) {
      setFileContent("");
      return;
    }

    if (contentCache[selectedFile.path] !== undefined) {
      setFileContent(contentCache[selectedFile.path]);
      return;
    }

    setIsLoadingContent(true);
    fetchFileContent(repositoryId, selectedFile.path)
      .then((content) => {
        setFileContent(content || "");
        setContentCache((prev) => ({ ...prev, [selectedFile.path]: content || "" }));
      })
      .catch(() => {
        setFileContent("");
      })
      .finally(() => {
        setIsLoadingContent(false);
      });
  }, [selectedFile?.path, repositoryId]);

  const handleSelectFile = (file: FileItem) => {
    setSelectedFile(file);
    const fileSymbols = symbols.filter((s) => s.file_path === file.path);
    setSelectedSymbol(fileSymbols.length > 0 ? fileSymbols[0] : null);
  };

  const handleSelectSymbol = (sym: SymbolItem) => {
    setSelectedSymbol(sym);
    if (sym.file_path && (!selectedFile || selectedFile.path !== sym.file_path)) {
      const parentFile = files.find((f) => f.path === sym.file_path);
      if (parentFile) {
        setSelectedFile(parentFile);
      }
    }
  };

  const filteredSymbols = symbols.filter((s) => {
    const matchesSearch =
      s.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (s.file_path && s.file_path.toLowerCase().includes(searchQuery.toLowerCase()));
    const matchesType = symbolFilter === "all" || s.symbol_type === symbolFilter;
    return matchesSearch && matchesType;
  });

  const currentFileSymbols = symbols.filter(
    (s) => selectedFile && s.file_path === selectedFile.path
  );

  const activeSymbolInFile = selectedSymbol && selectedFile && selectedSymbol.file_path === selectedFile.path
    ? selectedSymbol
    : null;

  // Compute lines to highlight
  const highlightLines = activeSymbolInFile
    ? Array.from(
        { length: Math.max(1, activeSymbolInFile.end_line - activeSymbolInFile.start_line + 1) },
        (_, i) => activeSymbolInFile.start_line + i
      )
    : [];

  const displayCode = fileContent
    ? fileContent
    : isLoadingContent
    ? `// Loading ${selectedFile?.path || "file"} from repository...`
    : activeSymbolInFile?.code_content
    ? activeSymbolInFile.code_content
    : `// ${selectedFile?.path || "Select a file to inspect"}\n// No preview content available.`;

  const codeStartLine = fileContent ? 1 : activeSymbolInFile?.start_line || 1;

  return (
    <div className="h-[calc(100vh-3.5rem)] flex flex-col md:flex-row overflow-hidden bg-[#F5EFE4]">
      {/* 1. Directory Tree & Symbols Sidebar (Left, 300px) */}
      <div className="w-full md:w-80 border-r border-[#E8DECF] bg-white flex flex-col shrink-0">
        {/* Search input */}
        <div className="p-3 border-b border-[#E8DECF]">
          <div className="flex items-center px-2.5 py-1.5 rounded-lg bg-[#F5EFE4] border border-[#E8DECF] text-xs">
            <Search className="w-3.5 h-3.5 text-[#6B665F] mr-2 shrink-0" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search file or symbol..."
              className="w-full bg-transparent border-none outline-none text-xs text-[#111111] placeholder:text-[#6B665F]"
            />
          </div>

          <div className="flex items-center space-x-1 mt-2">
            {["all", "function", "class"].map((type) => (
              <button
                key={type}
                onClick={() => setSymbolFilter(type)}
                className={`px-2 py-0.5 rounded text-[10px] font-mono uppercase tracking-wider transition-colors ${
                  symbolFilter === type
                    ? "bg-[#111111] text-white"
                    : "bg-[#F5EFE4] text-[#6B665F] hover:bg-[#E8DECF]"
                }`}
              >
                {type}
              </button>
            ))}
          </div>
        </div>

        {/* Directory Files List */}
        <div className="p-3 border-b border-[#E8DECF] overflow-y-auto max-h-56">
          <p className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2">
            Source Files ({files.length})
          </p>
          <div className="space-y-1">
            {files.map((f) => {
              const isSelected = selectedFile?.id === f.id;
              const dir = f.path.includes("/") ? f.path.slice(0, f.path.lastIndexOf("/")) : "";
              const filename = f.path.split("/").pop();

              return (
                <button
                  key={f.id}
                  onClick={() => handleSelectFile(f)}
                  className={`w-full flex items-center space-x-2 px-2.5 py-1.5 rounded-lg text-xs text-left truncate transition-colors ${
                    isSelected
                      ? "bg-[#111111] text-white font-medium shadow-sm"
                      : "text-[#111111] hover:bg-[#FAF6EE]"
                  }`}
                >
                  <FileCode
                    className={`w-3.5 h-3.5 shrink-0 ${
                      isSelected ? "text-white" : "text-[#6B665F]"
                    }`}
                  />
                  <div className="flex flex-col truncate leading-tight">
                    <span className="truncate font-mono text-[11px]">
                      {filename}
                    </span>
                    {dir && (
                      <span className={`text-[9px] font-mono truncate ${
                        isSelected ? "text-neutral-300" : "text-[#88837A]"
                      }`}>
                        {dir}
                      </span>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Symbols in Selected File */}
        <div className="flex-1 p-3 overflow-y-auto">
          <p className="text-[10px] font-mono uppercase text-[#6B665F] tracking-wider mb-2">
            {searchQuery ? `Search Results (${filteredSymbols.length})` : `Symbols in File (${currentFileSymbols.length})`}
          </p>
          <div className="space-y-1">
            {(searchQuery ? filteredSymbols : currentFileSymbols).map((sym) => {
              const isSelected = selectedSymbol?.id === sym.id;
              return (
                <button
                  key={sym.id}
                  onClick={() => handleSelectSymbol(sym)}
                  className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs transition-colors ${
                    isSelected
                      ? "bg-[#F5EFE4] border border-[#E8DECF] font-medium"
                      : "hover:bg-[#FAF6EE]"
                  }`}
                >
                  <div className="flex items-center space-x-2 truncate">
                    <Code2 className="w-3.5 h-3.5 text-[#111111] shrink-0" />
                    <span className="font-mono text-[11px] truncate text-[#111111]">
                      {sym.name}
                    </span>
                  </div>
                  <span className="text-[9px] font-mono text-[#6B665F] shrink-0">
                    L{sym.start_line}-{sym.end_line}
                  </span>
                </button>
              );
            })}
            {!searchQuery && currentFileSymbols.length === 0 && (
              <div className="p-3 text-center text-[11px] font-mono text-[#88837A] bg-[#FAF6EE] rounded-lg border border-dashed border-[#E8DECF]">
                No parsed AST functions in this file.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 2. Code Viewer (Center) */}
      <div className="flex-1 flex flex-col overflow-hidden bg-white">
        <div className="px-4 py-2.5 bg-[#FAF6EE] border-b border-[#E8DECF] flex items-center justify-between text-xs">
          <div className="flex items-center space-x-2 font-mono text-[#111111] truncate">
            <span className="text-[#6B665F]">Path:</span>
            <span className="font-medium truncate">{selectedFile?.path || "No file selected"}</span>
            {isLoadingContent && (
              <Loader2 className="w-3.5 h-3.5 animate-spin text-[#6B665F] ml-2" />
            )}
          </div>

          {activeSymbolInFile && onInvestigateSymbol && (
            <button
              onClick={() =>
                onInvestigateSymbol(activeSymbolInFile.name, selectedFile?.path || "")
              }
              className="flex items-center space-x-1.5 px-3 py-1 bg-[#111111] hover:bg-black text-white rounded-lg text-xs font-medium transition-colors shrink-0 shadow-sm"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Investigate `{activeSymbolInFile.name}`</span>
            </button>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          <CodeBlock
            code={displayCode}
            language={selectedFile?.language || "typescript"}
            filename={selectedFile?.path || "code"}
            startLine={codeStartLine}
            highlightLines={highlightLines}
          />
        </div>
      </div>

      {/* 3. Details Drawer (Right, 380px) */}
      <div className="w-full md:w-96 border-l border-[#E8DECF] bg-white flex flex-col shrink-0 overflow-y-auto p-5 space-y-6">
        {activeSymbolInFile ? (
          <>
            <div className="flex items-center justify-between pb-3 border-b border-[#E8DECF]">
              <div>
                <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F]">
                  {activeSymbolInFile.symbol_type} Details
                </span>
                <h3 className="text-base font-bold font-mono text-[#111111]">
                  {activeSymbolInFile.name}()
                </h3>
              </div>
              <button
                onClick={() => setSelectedSymbol(null)}
                className="p-1 rounded hover:bg-[#F5EFE4] text-[#6B665F]"
                title="Deselect symbol and view file info"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* WHAT IT DOES */}
            <div className="space-y-1">
              <h4 className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                What it does
              </h4>
              <p className="text-xs text-[#111111] leading-relaxed bg-[#FAF6EE] p-3 rounded-lg border border-[#E8DECF]">
                {activeSymbolInFile.what_it_does ||
                  activeSymbolInFile.docstring ||
                  (activeSymbolInFile.signature
                    ? `Defined as ${activeSymbolInFile.signature}`
                    : "Indexed code symbol.")}
              </p>
            </div>

            {/* WHY IT EXISTS */}
            <div className="space-y-1">
              <h4 className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                Why it exists
              </h4>
              <p className="text-xs text-[#111111] leading-relaxed bg-[#FAF6EE] p-3 rounded-lg border border-[#E8DECF]">
                {activeSymbolInFile.why_it_exists ||
                  "Click 'Investigate' above to run the 10-step AI Investigator for full commit origin and reasoning."}
              </p>
            </div>

            {/* HISTORY & COMMITS */}
            <div className="space-y-2">
              <h4 className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                Related Commits
              </h4>
              <div className="space-y-1.5">
                {(activeSymbolInFile.related_commits || []).length > 0 ? (
                  activeSymbolInFile.related_commits?.map((c, idx) => (
                    <div
                      key={idx}
                      className="p-2 rounded-lg border border-[#E8DECF] text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[10px] text-[#6B665F]">
                          SHA {c.sha.slice(0, 8)}
                        </span>
                        <span className="text-[10px] text-[#6B665F]">
                          {new Date(c.date).toLocaleDateString()}
                        </span>
                      </div>
                      <p className="text-xs font-medium text-[#111111]">
                        {c.message}
                      </p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-[#6B665F] italic">No commit history mapped specifically to this symbol yet.</p>
                )}
              </div>
            </div>

            {/* RELATED PRS & ISSUES */}
            <div className="space-y-2">
              <h4 className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                Related PRs & Issues
              </h4>
              <div className="space-y-1.5">
                {(activeSymbolInFile.related_prs || []).map((p, idx) => (
                  <div
                    key={idx}
                    className="flex items-center space-x-2 p-2 rounded-lg border border-[#E8DECF] text-xs"
                  >
                    <GitPullRequest className="w-3.5 h-3.5 text-[#111111]" />
                    <span className="font-medium text-[#111111]">
                      PR #{p.number}: {p.title}
                    </span>
                  </div>
                ))}
                {(activeSymbolInFile.related_issues || []).map((iss, idx) => (
                  <div
                    key={idx}
                    className="flex items-center space-x-2 p-2 rounded-lg border border-[#E8DECF] text-xs"
                  >
                    <BookOpen className="w-3.5 h-3.5 text-[#6B665F]" />
                    <span className="font-medium text-[#111111]">
                      Issue #{iss.number}: {iss.title}
                    </span>
                  </div>
                ))}
                {(activeSymbolInFile.related_prs || []).length === 0 &&
                  (activeSymbolInFile.related_issues || []).length === 0 && (
                    <p className="text-xs text-[#6B665F] italic">No linked PRs or issues recorded for this symbol.</p>
                  )}
              </div>
            </div>

            {/* REVIEWS */}
            <div className="space-y-2">
              <h4 className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                Review Context
              </h4>
              {(activeSymbolInFile.reviews || []).map((r, idx) => (
                <div
                  key={idx}
                  className="p-2.5 rounded-lg border border-[#E8DECF] bg-[#FAF6EE] text-xs space-y-1"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-[#111111]">
                      @{r.reviewer}
                    </span>
                    <span className="text-[10px] font-mono text-emerald-800 bg-emerald-50 px-1.5 rounded">
                      {r.state}
                    </span>
                  </div>
                  <p className="text-xs text-[#6B665F]">{r.comment}</p>
                </div>
              ))}
              {(activeSymbolInFile.reviews || []).length === 0 && (
                <p className="text-xs text-[#6B665F] italic">No review comments recorded.</p>
              )}
            </div>

            {/* TESTS */}
            <div className="space-y-2">
              <h4 className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                Verification Tests
              </h4>
              {(activeSymbolInFile.tests || []).map((t, idx) => (
                <div
                  key={idx}
                  className="flex items-center space-x-2 p-2 rounded-lg border border-[#E8DECF] text-xs font-mono"
                >
                  <TestTube2 className="w-3.5 h-3.5 text-emerald-700" />
                  <span className="truncate text-[#111111]">{t.path}</span>
                </div>
              ))}
              {(activeSymbolInFile.tests || []).length === 0 && (
                <p className="text-xs text-[#6B665F] italic">No test coverage mapped.</p>
              )}
            </div>
          </>
        ) : (
          /* File Information Drawer */
          <div className="space-y-5">
            <div className="pb-3 border-b border-[#E8DECF]">
              <span className="text-[10px] font-mono uppercase tracking-wider text-[#6B665F]">
                File Information
              </span>
              <h3 className="text-base font-bold font-mono text-[#111111] truncate mt-1">
                {selectedFile?.path.split("/").pop()}
              </h3>
            </div>

            <div className="space-y-2 text-xs">
              <div className="p-3 rounded-lg border border-[#E8DECF] bg-[#FAF6EE] space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[#6B665F]">Path</span>
                  <span className="font-mono text-[#111111] text-[11px] truncate max-w-[200px]" title={selectedFile?.path}>
                    {selectedFile?.path}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[#6B665F]">Language</span>
                  <span className="font-mono text-[#111111] font-medium">{selectedFile?.language || "Plain Text"}</span>
                </div>
                {selectedFile?.size_bytes !== undefined && (
                  <div className="flex items-center justify-between">
                    <span className="text-[#6B665F]">Size</span>
                    <span className="font-mono text-[#111111]">{(selectedFile.size_bytes / 1024).toFixed(1)} KB</span>
                  </div>
                )}
                <div className="flex items-center justify-between">
                  <span className="text-[#6B665F]">Parsed Symbols</span>
                  <span className="font-mono font-medium text-emerald-700">{currentFileSymbols.length}</span>
                </div>
              </div>
            </div>

            {currentFileSymbols.length > 0 ? (
              <div className="space-y-2">
                <h4 className="text-xs font-mono uppercase text-[#6B665F] tracking-wider">
                  Functions & Classes in this File
                </h4>
                <p className="text-xs text-[#6B665F]">
                  Select any symbol below to highlight its source code and inspect commit provenance:
                </p>
                <div className="space-y-1.5 pt-1">
                  {currentFileSymbols.map((s) => (
                    <button
                      key={s.id}
                      onClick={() => setSelectedSymbol(s)}
                      className="w-full flex items-center justify-between p-2 rounded-lg border border-[#E8DECF] hover:bg-[#FAF6EE] text-left transition-colors"
                    >
                      <div className="flex items-center space-x-2 truncate">
                        <Code2 className="w-3.5 h-3.5 text-[#111111]" />
                        <span className="font-mono text-xs text-[#111111] font-medium truncate">
                          {s.name}()
                        </span>
                      </div>
                      <span className="font-mono text-[10px] text-[#6B665F] shrink-0">
                        L{s.start_line}-{s.end_line}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="p-4 rounded-xl border border-dashed border-[#E8DECF] bg-[#FAF6EE] text-center space-y-2">
                <FileText className="w-6 h-6 text-[#6B665F] mx-auto opacity-60" />
                <p className="text-xs text-[#111111] font-medium">Non-AST Source File</p>
                <p className="text-[11px] text-[#6B665F] leading-relaxed">
                  This file does not declare parsed top-level functions or classes. You can view its complete contents in the center editor.
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
