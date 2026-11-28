"use client";

import { useEffect } from "react";
import { NavigationTab } from "@/lib/types";

interface UseKeyboardShortcutsProps {
  onOpenSearch?: () => void;
  onCloseModals?: () => void;
  onSelectTab?: (tab: NavigationTab) => void;
  isModalOpen?: boolean;
}

const TAB_INDEX_MAP: Record<string, NavigationTab> = {
  "1": "overview",
  "2": "repository",
  "3": "code",
  "4": "history",
  "5": "issues",
  "6": "pull-requests",
  "7": "investigator",
  "8": "contributor",
  "9": "maintainer",
};

export function useKeyboardShortcuts({
  onOpenSearch,
  onCloseModals,
  onSelectTab,
  isModalOpen = false,
}: UseKeyboardShortcutsProps) {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Ignore key events when user is typing in form inputs, textareas, or contenteditables
      const activeElement = document.activeElement;
      const isInput =
        activeElement instanceof HTMLInputElement ||
        activeElement instanceof HTMLTextAreaElement ||
        (activeElement as HTMLElement)?.isContentEditable;

      // 1. Command + K or Ctrl + K: Toggle Search
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        onOpenSearch?.();
        return;
      }

      // 2. Escape: Close modals or search overlays
      if (e.key === "Escape") {
        if (isModalOpen) {
          e.preventDefault();
          onCloseModals?.();
        }
        return;
      }

      // 3. Number keys 1-9 for navigation tabs (only when not typing in input)
      if (!isInput && !e.metaKey && !e.ctrlKey && !e.altKey && onSelectTab) {
        const targetTab = TAB_INDEX_MAP[e.key];
        if (targetTab) {
          e.preventDefault();
          onSelectTab(targetTab);
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onOpenSearch, onCloseModals, onSelectTab, isModalOpen]);
}
