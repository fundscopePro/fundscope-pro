import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, KeyRound, LockKeyhole, Mail, ShieldCheck, UserRound } from "lucide-react";
import { useAuth } from "./AuthContext";
import { supabase } from "./lib/supabase";

type AuthMode = "signin" | "signup" | "forgot" | "update";
type BackendCheck = "idle" | "checking" | "verified" | "unavailable" | "rejected";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");

export function AuthPage({ onBack }: { onBack: () => void }) {
  const {
    user, session, loading, configured, recovery, authError, signOut, finishRecovery,
  } = useAuth();
  const [mode, setMode] = useState<AuthMode>(recovery ? "update" : "signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [backendCheck, setBackendCheck] = useState<BackendCheck>("idle");

  useEffect(() => {
    if (recovery) setMode("update");
  }, [recovery]);

  useEffect(() => {
    if (!user || !session?.access_token) {
      setBackendCheck("idle");
      return;
    }
    const controller = new AbortController();
    setBackendCheck("checking");
    fetch(`${API_BASE}/api/v1/auth/me`, {
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${session.access_token}`,
      },
    }).then((response) => {
      if (response.ok) setBackendCheck("verified");
      else if (response.status === 401 || response.status === 403) setBackendCheck("rejected");
      else setBackendCheck("unavailable");
    }).catch((reason: unknown) => {
      if (reason instanceof Error && reason.name === "AbortError") return;
      setBackendCheck("unavailable");
    });
    return () => controller.abort();
  }, [user?.id, session?.access_token]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!supabase) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      if (mode === "signup") {
        if (password.length < 12) {
          throw new Error("Use a password with at least 12 characters.");
        }
        const { data, error: authError } = await supabase.auth.signUp({
          email: email.trim(),
          password,
          options: { emailRedirectTo: window.location.origin },
        });
        if (authError) throw authError;
        if (!data.session) {
          setMessage("Account created. Check your email to confirm the address, then sign in.");
        } else {
          setMessage("Your account is ready.");
        }
      } else if (mode === "signin") {
        const { error: authError } = await supabase.auth.signInWithPassword({
          email: email.trim(),
          password,
        });
        if (authError) throw authError;
        setMessage("Signed in successfully.");
      } else if (mode === "forgot") {
        const { error: authError } = await supabase.auth.resetPasswordForEmail(
          email.trim(),
          { redirectTo: window.location.origin },
        );
        if (authError) throw authError;
        setMessage("If an account exists for this address, a password-reset email will be sent.");
      } else {
        if (password.length < 12) {
          throw new Error("Use a password with at least 12 characters.");
        }
        if (password !== confirmPassword) {
          throw new Error("The new passwords do not match.");
        }
        const { error: authError } = await supabase.auth.updateUser({ password });
        if (authError) throw authError;
        finishRecovery();
        setPassword("");
        setConfirmPassword("");
        setMode("signin");
        setMessage("Password updated. Your account is ready to use.");
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Authentication could not be completed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleSignOut() {
    setBusy(true);
    setError("");
    try {
      await signOut();
      setMessage("You have signed out.");
      setBackendCheck("idle");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Sign out failed.");
    } finally {
      setBusy(false);
    }
  }

  if (!configured) {
    return (
      <section className="auth-shell">
        <div className="auth-card">
          <div className="auth-card-icon"><LockKeyhole size={22}/></div>
          <span className="eyebrow">ACCOUNT SECURITY</span>
          <h2>Authentication setup pending</h2>
          <p>Fundscope's public research pages remain available. Account sign-in will activate after the Supabase project URL and publishable key are configured for this frontend.</p>
          <div className="auth-status-row"><AlertCircle size={16}/><span>Public browsing is available; private account features remain locked.</span></div>
          <button className="secondary-action" onClick={onBack}><ArrowLeft size={14}/> Back to research</button>
        </div>
      </section>
    );
  }

  if (loading) {
    return <div className="auth-loading">Checking your secure session…</div>;
  }

  if (user && !recovery) {
    return (
      <section className="auth-shell">
        <div className="auth-card account-card">
          <div className="auth-card-icon"><UserRound size={22}/></div>
          <span className="eyebrow">YOUR FUNDSCOPE ACCOUNT</span>
          <h2>Account overview</h2>
          <p>Signed in identity and API verification status. Account roles are assigned separately by the platform and cannot be self-selected here.</p>
          <div className="account-identity">
            <div className="account-avatar">{(user.email?.[0] || "U").toUpperCase()}</div>
            <div><strong>{user.email || "Email not available"}</strong><small>{user.email_confirmed_at ? "Email confirmed" : "Email confirmation pending"}</small></div>
          </div>
          <div className="auth-status-row">
            {backendCheck === "verified" ? <CheckCircle2 size={16}/> : backendCheck === "checking" ? <ShieldCheck size={16}/> : <AlertCircle size={16}/>}
            <span>
              {backendCheck === "verified" ? "Backend verified this access token with Supabase Auth."
                : backendCheck === "checking" ? "Verifying account with the Fundscope API…"
                : backendCheck === "rejected" ? "The API rejected this session. Sign in again or contact support."
                : "The API identity check is unavailable. Private API features remain locked until verification succeeds."}
            </span>
          </div>
          {authError && <div className="auth-message auth-error"><AlertCircle size={15}/>{authError}</div>}
          {authError && <div className="auth-message auth-error"><AlertCircle size={15}/>{authError}</div>}
          {error && <div className="auth-message auth-error"><AlertCircle size={15}/>{error}</div>}
          {message && <div className="auth-message auth-success"><CheckCircle2 size={15}/>{message}</div>}
          <div className="auth-button-row">
            <button className="secondary-action" onClick={onBack}><ArrowLeft size={14}/> Back to research</button>
            <button className="auth-submit auth-signout" onClick={handleSignOut} disabled={busy}>{busy ? "Signing out…" : "Sign out"}</button>
          </div>
        </div>
      </section>
    );
  }

  const title = mode === "signup" ? "Create your account"
    : mode === "forgot" ? "Reset your password"
    : mode === "update" ? "Choose a new password"
    : "Welcome back";
  const description = mode === "signup" ? "Create a secure account for private research tools and future portfolio features."
    : mode === "forgot" ? "We'll send a secure password-reset link if an account exists for this email."
    : mode === "update" ? "Choose a new password to secure your Fundscope account."
    : "Sign in to access your private Fundscope workspace.";

  return (
    <section className="auth-shell">
      <div className="auth-card">
        <div className="auth-card-icon"><LockKeyhole size={22}/></div>
        <span className="eyebrow">SECURE ACCOUNT ACCESS</span>
        <h2>{title}</h2>
        <p>{description}</p>
        {mode !== "update" && (
          <div className="auth-mode-tabs">
            <button className={mode === "signin" ? "selected" : ""} onClick={() => { setMode("signin"); setError(""); setMessage(""); }}>Sign in</button>
            <button className={mode === "signup" ? "selected" : ""} onClick={() => { setMode("signup"); setError(""); setMessage(""); }}>Create account</button>
          </div>
        )}
        <form className="auth-form" onSubmit={handleSubmit}>
          {mode !== "update" && (
            <label>Email address
              <span className="auth-input-wrap"><Mail size={15}/><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" autoComplete="email" required/></span>
            </label>
          )}
          {mode !== "forgot" && (
            <label>{mode === "update" ? "New password" : "Password"}
              <span className="auth-input-wrap"><KeyRound size={15}/><input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder={mode === "signup" || mode === "update" ? "At least 12 characters" : "Your password"} autoComplete={mode === "signup" || mode === "update" ? "new-password" : "current-password"} minLength={mode === "signup" || mode === "update" ? 12 : 1} required/></span>
            </label>
          )}
          {mode === "update" && (
            <label>Confirm new password
              <span className="auth-input-wrap"><KeyRound size={15}/><input type="password" value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} placeholder="Enter the new password again" autoComplete="new-password" minLength={12} required/></span>
            </label>
          )}
          {error && <div className="auth-message auth-error"><AlertCircle size={15}/>{error}</div>}
          {message && <div className="auth-message auth-success"><CheckCircle2 size={15}/>{message}</div>}
          <button className="auth-submit" type="submit" disabled={busy}>
            {busy ? "Please wait…" : mode === "signup" ? "Create secure account"
              : mode === "forgot" ? "Send reset link"
              : mode === "update" ? "Update password"
              : "Sign in"}
          </button>
        </form>
        {mode === "signin" && <button className="auth-text-link" onClick={() => { setMode("forgot"); setError(""); setMessage(""); }}>Forgot password?</button>}
        {mode === "forgot" && <button className="auth-text-link" onClick={() => { setMode("signin"); setError(""); setMessage(""); }}>Back to sign in</button>}
        {mode === "update" && <div className="auth-status-row"><ShieldCheck size={16}/>Password reset session detected. Complete the update before continuing.</div>}
        <div className="auth-card-footer"><ShieldCheck size={14}/> Public research remains open. Private account data is never public.</div>
        <button className="auth-back-link" onClick={onBack}><ArrowLeft size={13}/> Return to public research</button>
      </div>
    </section>
  );
}
