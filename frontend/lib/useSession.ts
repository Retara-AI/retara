"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getMe, logout as apiLogout, type AuthUser } from "@/lib/api/auth";

export interface SessionState {
  user: AuthUser | null;
  loading: boolean;
  error: string | null;
  loggingOut: boolean;
  logoutError: string | null;
  reload: () => void;
  logout: () => Promise<void>;
}

/**
 * Shared workspace session: loads the signed-in user, enforces the
 * must-change-password redirect, and exposes logout for workspace pages.
 */
export function useSession(): SessionState {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadSession() {
      const result = await getMe({ redirectOn401: true });
      if (!active) return;

      if (result.ok) {
        if (result.user.must_change_password) {
          router.replace("/change-password");
          return;
        }
        setUser(result.user);
        setError(null);
        setLoading(false);
        return;
      }

      if (result.unauthenticated) {
        router.replace("/login?reason=expired");
        return;
      }

      setError(result.error.message);
      setLoading(false);
    }

    void loadSession();

    return () => {
      active = false;
    };
  }, [router, reloadKey]);

  const reload = useCallback(() => {
    setLoading(true);
    setError(null);
    setReloadKey((key) => key + 1);
  }, []);

  const logout = useCallback(async () => {
    if (loggingOut) return;
    setLoggingOut(true);
    setLogoutError(null);

    const result = await apiLogout();
    if (result.ok) {
      router.replace("/login");
      return;
    }

    setLoggingOut(false);
    setLogoutError(result.error.message);
  }, [loggingOut, router]);

  return {
    user,
    loading,
    error,
    loggingOut,
    logoutError,
    reload,
    logout,
  };
}
