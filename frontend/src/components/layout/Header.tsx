"use client";

import React from "react";
import {
  Activity,
  Menu,
  Search,
  Sparkles,
} from "lucide-react";

interface HeaderProps {
  onToggleMobileMenu?: () => void;
  onOpenInvestigator?: () => void;
  onOpenSearch?: () => void;
  repositoryName?: string;
  status?: string;
  isDemoMode?: boolean;
  activeTab?: string;
}

export function Header({
  onToggleMobileMenu,
  onOpenInvestigator,
  onOpenSearch,
  repositoryName = "No repository selected",
  status = "ready",
}: HeaderProps) {
  return (
    <header className="h-14 border-b border-[#E8DECF] bg-[#F5EFE4]/80 backdrop-blur-md px-6 flex items-center justify-between sticky top-0 z-20">
      <div className="flex items-center space-x-3">
        {onToggleMobileMenu && (
          <button
            onClick={onToggleMobileMenu}
            className="md:hidden p-1.5 rounded-lg border border-[#E8DECF] hover:bg-[#E8DECF] text-[#111111]"
            aria-label="Toggle menu"
          >
            <Menu className="w-4 h-4" />
          </button>
        )}

        <div className="flex items-center space-x-2">
          <span className="text-xs font-mono text-[#6B665F]">Repo:</span>
          <span className="text-xs font-semibold text-[#111111] font-mono">
            {repositoryName}
          </span>
          <span className="px-2 py-0.5 text-[10px] font-mono uppercase bg-white border border-[#E8DECF] rounded-full text-[#111111]">
            {status}
          </span>
        </div>
      </div>

      <div className="flex items-center space-x-3">
        <div
          onClick={onOpenSearch}
          className="hidden sm:flex items-center space-x-2 px-3 py-1.5 rounded-lg bg-white border border-[#E8DECF] text-xs text-[#6B665F] cursor-pointer hover:border-[#111111]/30 transition-colors"
        >
          <Search className="w-3.5 h-3.5 text-[#6B665F]" />
          <span className="text-xs w-48 text-[#6B665F] select-none">
            Search code, commits, symbols...
          </span>
          <kbd className="px-1.5 py-0.5 text-[10px] bg-[#F5EFE4] border border-[#E8DECF] rounded font-mono text-[#6B665F]">
            ⌘K
          </kbd>
        </div>

        {onOpenInvestigator && (
          <button
            onClick={onOpenInvestigator}
            className="flex items-center space-x-1.5 px-3 py-1.5 bg-[#111111] text-white rounded-lg text-xs font-medium hover:bg-black transition-colors cursor-pointer"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Investigate</span>
          </button>
        )}

        <div className="flex items-center space-x-1 text-[11px] text-[#6B665F] font-mono pl-2 border-l border-[#E8DECF]">
          <Activity className="w-3.5 h-3.5 text-emerald-600" />
          <span>API Connected</span>
        </div>
      </div>
    </header>
  );
}
