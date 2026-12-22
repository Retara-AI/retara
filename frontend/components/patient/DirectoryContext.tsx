"use client";

import { createContext, useState, type ReactNode } from "react";

// Keep the directory state while moving between results and a profile.
export const EMPTY_FILTERS = { q: "", name: "", specialty: "", city: "" };

function useDirectoryState() {
  return {
    tab: useState<"doctors" | "clinics">("doctors"),
    draft: useState(EMPTY_FILTERS),
    applied: useState(EMPTY_FILTERS),
    page: useState(1),
  };
}

export const DirectoryContext = createContext<ReturnType<typeof useDirectoryState> | null>(null);

export function DirectoryProvider({ children }: { children: ReactNode }) {
  const state = useDirectoryState();
  return <DirectoryContext.Provider value={state}>{children}</DirectoryContext.Provider>;
}
