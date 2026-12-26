import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { Session, User } from "@supabase/supabase-js";
import { isSupabaseAuthConfigured, supabase } from "./lib/supabase";

type AuthContextValue = {
  user: User | null;
  session: Session | null;
  loading: boolean;
  configured: boolean;
  recovery: boolean;
  authError: string;
  roles: string[];
  backendStatus: "idle" | "checking" | "verified" | "unavailable" | "rejected";
  signOut: () => Promise<void>;
  finishRecovery: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);
  const [recovery, setRecovery] = useState(false);
  const [authError, setAuthError] = useState("");
  const [roles, setRoles] = useState<string[]>([]);
  const [backendStatus, setBackendStatus] = useState<
    "idle" | "checking" | "verified" | "unavailable" | "rejected"
  >("idle");

  useEffect(() => {
    if (!supabase) {
      setLoading(false);
      return;
    }

    let active = true;
    let authEventReceived = false;

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, nextSession) => {
      authEventReceived = true;
      if (!active) return;
      setSession(nextSession);
      setUser(nextSession?.user ?? null);
      setAuthError("");
      if (event === "PASSWORD_RECOVERY") setRecovery(true);
      if (event === "SIGNED_OUT") setRecovery(false);
      setLoading(false);
    });

    supabase.auth.getSession().then(({ data, error }) => {
      if (!active || authEventReceived) return;
      if (error) setAuthError("Your saved sign-in session could not be restored.");
      setSession(data.session);
      setUser(data.session?.user ?? null);
      setLoading(false);
    });

    return () => {
      active = false;
      subscription.unsubscribe();
    };
  }, []);

  useEffect(() => {
    const accessToken = session?.access_token;
    if (!user?.id || !accessToken) {
      setRoles([]);
      setBackendStatus("idle");
      return;
    }

    const controller = new AbortController();
    const apiBase = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");
    setRoles([]);
    setBackendStatus("checking");
    fetch(`${apiBase}/api/v1/auth/me`, {
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
    }).then(async (response) => {
      if (response.status === 401 || response.status === 403) {
        setRoles([]);
        setBackendStatus("rejected");
        return;
      }
      if (!response.ok) throw new Error("The Fundscope API could not verify this session.");
      const payload = await response.json();
      const allowedRoles = ["advisor", "researcher", "data_steward", "platform_admin"];
      const serverRoles = Array.isArray(payload?.roles)
        ? payload.roles.filter((role: unknown): role is string =>
            typeof role === "string" && allowedRoles.includes(role),
          )
        : [];
      setRoles(Array.from(new Set<string>(serverRoles)).sort());
      setBackendStatus("verified");
    }).catch((reason: unknown) => {
      if (reason instanceof Error && reason.name === "AbortError") return;
      setRoles([]);
      setBackendStatus("unavailable");
    });

    return () => controller.abort();
  }, [user?.id, session?.access_token]);

  const value = useMemo<AuthContextValue>(() => ({
    user,
    session,
    loading,
    configured: isSupabaseAuthConfigured,
    recovery,
    authError,
    roles,
    backendStatus,
    signOut: async () => {
      if (!supabase) throw new Error("Authentication is not configured.");
      const { error } = await supabase.auth.signOut();
      if (error) throw error;
    },
    finishRecovery: () => setRecovery(false),
  }), [user, session, loading, recovery, authError, roles, backendStatus]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider.");
  return context;
}
