"use client";

import React from "react";
import {
  BookOpen,
  Code2,
  FolderGit2,
  GitBranch,
  GitCommit,
  GitPullRequest,
  Home,
  MessageSquareCode,
  Settings,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { NavigationTab } from "@/lib/types";

interface SidebarProps {
  activeTab: NavigationTab;
  onSelectTab: (tab: NavigationTab) => void;
  repositoryName?: string;
}

interface NavItem {
  id: NavigationTab;
  label: string;
  icon: React.ElementType;
  badge?: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "overview", label: "Overview", icon: Home },
  { id: "repository", label: "Repository", icon: FolderGit2 },
  { id: "code", label: "Code", icon: Code2 },
  { id: "history", label: "History", icon: GitCommit },
  { id: "issues", label: "Issues", icon: BookOpen },
  { id: "pull-requests", label: "Pull Requests", icon: GitPullRequest },
  { id: "investigator", label: "AI Investigator", icon: Sparkles, badge: "AI" },
  { id: "contributor", label: "Contributor", icon: Users },
  { id: "maintainer", label: "Maintainer", icon: ShieldCheck },
  { id: "settings", label: "Settings", icon: Settings },
];

export function Sidebar({
  activeTab,
  onSelectTab,
  repositoryName = "No repository selected",
}: SidebarProps) {
  return (
    <aside className="w-64 h-screen bg-[#F5EFE4] border-r border-[#E8DECF] flex flex-col justify-between shrink-0 select-none">
      {/* Brand & Repository selector */}
      <div>
        <div className="p-5 border-b border-[#E8DECF]">
          <div className="flex items-center space-x-2.5">
            <div className="w-8 h-8 rounded-lg bg-[#111111] text-white flex items-center justify-center font-bold text-sm tracking-wider">
              KC
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-tight text-[#111111]">
                KNOWCODE
              </h1>
              <p className="text-[10px] text-[#6B665F] font-mono leading-none mt-0.5">
                PROVENANCE ENGINE
              </p>
            </div>
          </div>

          <div className="mt-4 px-2.5 py-1.5 rounded-lg bg-white border border-[#E8DECF] flex items-center justify-between">
            <div className="flex items-center space-x-2 truncate">
              <GitBranch className="w-3.5 h-3.5 text-[#6B665F] shrink-0" />
              <span className="text-xs font-mono text-[#111111] truncate">
                {repositoryName}
              </span>
            </div>
            <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" title="Ready & Indexed" />
          </div>
        </div>

        {/* Navigation items */}
        <nav className="p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;

            return (
              <button
                key={item.id}
                onClick={() => onSelectTab(item.id)}
                className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                  isActive
                    ? "bg-[#111111] text-white shadow-sm"
                    : "text-[#111111] hover:bg-[#E8DECF] hover:text-black"
                }`}
              >
                <div className="flex items-center space-x-2.5">
                  <Icon
                    className={`w-4 h-4 ${
                      isActive ? "text-white" : "text-[#6B665F]"
                    }`}
                  />
                  <span>{item.label}</span>
                </div>

                {item.badge && (
                  <span
                    className={`px-1.5 py-0.2 text-[9px] font-mono uppercase rounded tracking-wider ${
                      isActive
                        ? "bg-white text-[#111111]"
                        : "bg-[#E8DECF] text-[#111111]"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      {/* Footer info */}
      <div className="p-4 border-t border-[#E8DECF] text-[11px] text-[#6B665F]">
        <div className="flex items-center space-x-1.5 text-xs font-medium text-[#111111] mb-1">
          <MessageSquareCode className="w-3.5 h-3.5" />
          <span>Evidence First</span>
        </div>
        <p className="leading-tight text-[10px]">
          "Know the code. Know its history. Contribute with confidence."
        </p>
      </div>
    </aside>
  );
}
