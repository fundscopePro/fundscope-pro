import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, ArrowDownRight, CheckCircle2, Clock3, Database, FileSearch, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { useAuth } from "./AuthContext";

type CaseSummary = {
  id: number; scheme_id: number; scheme_name: string; effective_date: string;
  dataset: string; currency: string; status: "open" | "reopened" | "resolved";
  opened_at: string; updated_at: string; resolved_at: string | null;
};
type Candidate = {
  id: number; provider_code: string; nav: string; raw_value: string; currency: string;
  source_url: string; effective_date: string; retrieved_at: string; validation_state: string;
  review_state: string; is_currently_selected: boolean;
  archive: { sha256: string | null; byte_size: number | null; retrieved_at: string | null };
};
type ReviewEvent = {
  id: number; source_observation_id: number | null; event_type: string; actor_type: string;
  actor_subject: string; reason: string | null; details: Record<string, unknown> | null;
  occurred_at: string;
};
type CaseDetail = CaseSummary & { candidates: Candidate[]; events: ReviewEvent[] };
type RoleAuditEvent = { id: number; role_code: string; event_type: string; actor_subject: string; reason: string; occurred_at: string };
type RoleSnapshot = { target_user_id: string; target_email: string | null; roles: string[]; events: RoleAuditEvent[] };

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "https://fundscope-pro-api.onrender.com").replace(/\/$/, "");
const isPending = (candidate: Candidate) =>
  candidate.review_state === "marked_discrepant" || candidate.review_state === "candidate_added";

async function responseError(response: Response): Promise<string> {
  try {
    const payload = await response.json();
    return typeof payload?.detail === "string" ? payload.detail : "The request could not be completed.";
  } catch {
    return "The request could not be completed.";
  }
}

export function DataStewardWorkspace() {
  const { session, backendStatus, roles } = useAuth();
  const token = session?.access_token;
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | null>(null);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [reason, setReason] = useState("");
  const [loadingCases, setLoadingCases] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [roleTargetId, setRoleTargetId] = useState("");
  const [roleCode, setRoleCode] = useState<"advisor" | "researcher" | "data_steward" | "platform_admin">("data_steward");
  const [roleAction, setRoleAction] = useState<"grant" | "revoke">("grant");
  const [roleReason, setRoleReason] = useState("");
  const [roleSnapshot, setRoleSnapshot] = useState<RoleSnapshot | null>(null);
  const [roleBusy, setRoleBusy] = useState(false);
  const [roleError, setRoleError] = useState("");
  const [roleNotice, setRoleNotice] = useState("");

  const headers = useMemo<Record<string, string>>(
    () => ({
      Accept: "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    }),
    [token],
  );

  const loadCases = useCallback(async () => {
    if (!token) return;
    setLoadingCases(true);
    setError("");
    try {
      const [openResponse, reopenedResponse] = await Promise.all([
        fetch(`${API_BASE}/api/v1/admin/nav-reconciliation/cases?case_status=open&limit=100`, { headers }),
        fetch(`${API_BASE}/api/v1/admin/nav-reconciliation/cases?case_status=reopened&limit=100`, { headers }),
      ]);
      if (!openResponse.ok) throw new Error(await responseError(openResponse));
      if (!reopenedResponse.ok) throw new Error(await responseError(reopenedResponse));
      const [openPayload, reopenedPayload] = await Promise.all([openResponse.json(), reopenedResponse.json()]);
      const items = [...(openPayload.items || []), ...(reopenedPayload.items || [])]
        .sort((a: CaseSummary, b: CaseSummary) => b.updated_at.localeCompare(a.updated_at));
      setCases(items);
      setSelectedCaseId((current) =>
        current && items.some((item: CaseSummary) => item.id === current)
          ? current : items[0]?.id ?? null,
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Discrepancy cases could not be loaded.");
    } finally {
      setLoadingCases(false);
    }
  }, [headers, token]);

  const loadDetail = useCallback(async (caseId: number) => {
    if (!token) return;
    setLoadingDetail(true);
    try {
      const response = await fetch(`${API_BASE}/api/v1/admin/nav-reconciliation/cases/${caseId}`, { headers });
      if (!response.ok) throw new Error(await responseError(response));
      setDetail(await response.json());
    } catch (cause) {
      setDetail(null);
      setError(cause instanceof Error ? cause.message : "Case evidence could not be loaded.");
    } finally {
      setLoadingDetail(false);
    }
  }, [headers, token]);

  useEffect(() => { void loadCases(); }, [loadCases]);
  useEffect(() => {
    if (selectedCaseId !== null) void loadDetail(selectedCaseId);
    else setDetail(null);
  }, [loadDetail, selectedCaseId]);

  async function decide(candidateId: number, action: "accept" | "reject") {
    if (!token || !selectedCaseId) return;
    if (reason.trim().length < 10) {
      setError("Write a meaningful review reason of at least 10 characters.");
      return;
    }
    setBusyAction(`${action}:${candidateId}`);
    setError("");
    setNotice("");
    try {
      const response = await fetch(
        `${API_BASE}/api/v1/admin/nav-reconciliation/cases/${selectedCaseId}/decisions`,
        {
          method: "POST",
          headers: { ...headers, "Content-Type": "application/json" },
          body: JSON.stringify({
            source_observation_id: candidateId, action, reason: reason.trim(),
            idempotency_key: `ui-${crypto.randomUUID()}`,
          }),
        },
      );
      if (!response.ok) throw new Error(await responseError(response));
      const result = await response.json();
      setNotice(action === "accept"
        ? "Candidate accepted as the canonical NAV. Trust state remains unverified."
        : "Candidate rejected. The retained canonical NAV was not overwritten.");
      setReason("");
      await loadCases();
      if (result.case_status !== "resolved") {
        await loadDetail(selectedCaseId);
      } else {
        setDetail(null);
      }
      if (result.case_status === "resolved") {
        setNotice((current) => `${current} The discrepancy case is now resolved.`);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The review decision could not be saved.");
    } finally {
      setBusyAction(null);
    }
  }




  async function inspectRoleTarget() {
    if (!token || !roles.includes("platform_admin")) return;
    if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(roleTargetId.trim())) {
      setRoleError("Enter a valid Supabase Auth account UUID.");
      return;
    }
    setRoleBusy(true);
    setRoleError("");
    setRoleNotice("");
    try {
      const response = await fetch(
        `${API_BASE}/api/v1/admin/platform-roles/${roleTargetId.trim()}`,
        { headers },
      );
      if (!response.ok) throw new Error(await responseError(response));
      setRoleSnapshot(await response.json());
    } catch (cause) {
      setRoleSnapshot(null);
      setRoleError(cause instanceof Error ? cause.message : "Account roles could not be loaded.");
    } finally {
      setRoleBusy(false);
    }
  }

  async function submitRoleChange() {
    if (!token || !roles.includes("platform_admin") || !roleTargetId.trim()) return;
    if (roleReason.trim().length < 10) {
      setRoleError("Provide a meaningful role-change reason of at least 10 characters.");
      return;
    }
    setRoleBusy(true);
    setRoleError("");
    setRoleNotice("");
    try {
      const response = await fetch(`${API_BASE}/api/v1/admin/platform-roles`, {
        method: "POST",
        headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({
          target_user_id: roleTargetId.trim(),
          role_code: roleCode,
          action: roleAction,
          reason: roleReason.trim(),
          idempotency_key: `ui-${crypto.randomUUID()}`,
        }),
      });
      if (!response.ok) throw new Error(await responseError(response));
      const result = await response.json();
      setRoleNotice(`Role ${result.action} event #${result.event_id} recorded. The target user must sign out and back in to refresh their role view.`);
      setRoleReason("");
      const detailResponse = await fetch(
        `${API_BASE}/api/v1/admin/platform-roles/${roleTargetId.trim()}`,
        { headers },
      );
      if (detailResponse.ok) setRoleSnapshot(await detailResponse.json());
    } catch (cause) {
      setRoleError(cause instanceof Error ? cause.message : "The role change could not be saved.");
    } finally {
      setRoleBusy(false);
    }
  }

  if (!token || !roles.some((role) => role === "data_steward" || role === "platform_admin")) {
    return <section className="steward-empty"><ShieldCheck size={28}/><h2>Data steward access required</h2><p>This workspace is available only to accounts with a server-assigned data steward or platform administrator role.</p></section>;
  }
  if (backendStatus === "unavailable" || backendStatus === "rejected") {
    return <section className="steward-empty"><AlertCircle size={28}/><h2>Account verification unavailable</h2><p>Fundscope could not verify your current API session. Review actions remain locked until the backend confirms your identity and role.</p></section>;
  }

  const pendingCandidates = detail?.candidates.filter(isPending) ?? [];

  return (
    <section className="steward-workspace">
      <div className="steward-intro">
        <div><div className="eyebrow">CONTROLLED DATA OPERATIONS</div><h2>NAV reconciliation desk</h2><p>Review archived source evidence, resolve discrepancies and preserve every decision. A reviewer selection never automatically promotes data to verified.</p></div>
        <div className="steward-role"><ShieldCheck size={15}/>{roles.includes("platform_admin") ? "PLATFORM ADMIN" : "DATA STEWARD"}</div>
      </div>
      {error && <div className="steward-message steward-error"><AlertCircle size={15}/>{error}</div>}
      {notice && <div className="steward-message steward-success"><CheckCircle2 size={15}/>{notice}</div>}

      {roles.includes("platform_admin") && <section className="steward-role-admin">
        <div className="steward-section-heading"><div><span className="eyebrow">PRIVILEGED ACCESS CONTROL</span><strong>Platform role administration</strong></div><span>PLATFORM ADMIN ONLY</span></div>
        <div className="steward-role-form">
          <label>Target account UUID<input value={roleTargetId} onChange={(event) => setRoleTargetId(event.target.value)} placeholder="Paste the target account UUID from its Account page"/></label>
          <button className="steward-icon-button steward-inspect-button" onClick={() => void inspectRoleTarget()} disabled={roleBusy || !roleTargetId.trim()}>{roleBusy ? "…" : "Inspect account"}</button>
          <label>Role<select value={roleCode} onChange={(event) => setRoleCode(event.target.value as typeof roleCode)}><option value="advisor">Advisor</option><option value="researcher">Researcher</option><option value="data_steward">Data Steward</option><option value="platform_admin">Platform Admin</option></select></label>
          <label>Action<select value={roleAction} onChange={(event) => setRoleAction(event.target.value as typeof roleAction)}><option value="grant">Grant role</option><option value="revoke">Revoke role</option></select></label>
        </div>
        <label className="steward-role-reason-label">Reason for this access change<textarea value={roleReason} onChange={(event) => setRoleReason(event.target.value)} rows={2} placeholder="Record the approval and business reason for this permission change…"/></label>
        <div className="steward-role-actions"><span>Role changes are audited. The final platform administrator cannot be revoked.</span><button onClick={() => void submitRoleChange()} disabled={roleBusy || roleReason.trim().length < 10 || !roleTargetId.trim()}>{roleBusy ? "Saving…" : `${roleAction === "grant" ? "Grant" : "Revoke"} ${roleCode.replace(/_/g, " ")}`}</button></div>
        {roleError && <div className="steward-message steward-error"><AlertCircle size={14}/>{roleError}</div>}
        {roleNotice && <div className="steward-message steward-success"><CheckCircle2 size={14}/>{roleNotice}</div>}
        {roleSnapshot && <div className="steward-role-snapshot">
          <div><strong>{roleSnapshot.target_email || roleSnapshot.target_user_id}</strong><span>{roleSnapshot.roles.length ? roleSnapshot.roles.join(" · ").replace(/_/g, " ") : "No active platform roles"}</span></div>
          <small>{roleSnapshot.events.length} recent role events</small>
          {roleSnapshot.events.map((event) => <div className="steward-role-event" key={event.id}><strong>{event.role_code.replace(/_/g, " ")} · {event.event_type}</strong><span>{event.actor_subject} · {new Date(event.occurred_at).toLocaleString()}</span><p>{event.reason}</p></div>)}
        </div>}
      </section>}
      <div className="steward-layout">
        <aside className="steward-case-list">
          <div className="steward-section-heading"><div><span className="eyebrow">REVIEW QUEUE</span><strong>{cases.length} open cases</strong></div><button className="steward-icon-button" onClick={() => void loadCases()} disabled={loadingCases} aria-label="Refresh cases"><RefreshCw size={15} className={loadingCases ? "spin" : ""}/></button></div>
          {loadingCases ? <div className="steward-list-empty"><RefreshCw size={17} className="spin"/> Loading cases…</div>
            : cases.length === 0 ? <div className="steward-list-empty"><CheckCircle2 size={19}/> No open discrepancies.</div>
            : cases.map((item) => (
              <button key={item.id} className={`steward-case-item ${selectedCaseId === item.id ? "selected" : ""}`} onClick={() => { setSelectedCaseId(item.id); setNotice(""); setError(""); }}>
                <div><strong>{item.scheme_name}</strong><span className={`steward-status steward-status-${item.status}`}>{item.status}</span></div>
                <small>{item.effective_date} · {item.dataset === "sif" ? "SIF" : "MUTUAL FUND"}</small>
                <small>Case #{item.id} · Updated {new Date(item.updated_at).toLocaleString()}</small>
              </button>
            ))}
        </aside>
        <div className="steward-case-detail">
          {loadingDetail ? <div className="steward-list-empty"><RefreshCw size={17} className="spin"/> Loading source evidence…</div>
            : !detail ? <div className="steward-list-empty"><FileSearch size={21}/> Select a discrepancy case to inspect its evidence.</div>
            : <>
              <div className="steward-detail-heading">
                <div><div className="eyebrow">CASE #{detail.id} · {detail.dataset.toUpperCase()}</div><h3>{detail.scheme_name}</h3><p>{detail.effective_date} · {detail.currency} · {detail.status.toUpperCase()}</p></div>
                <div className="steward-pending-count"><strong>{pendingCandidates.length}</strong><span>PENDING CANDIDATES</span></div>
              </div>
              <div className="steward-policy-note"><ShieldCheck size={16}/><span>Only archived candidates are reviewable. Accepting changes the selected NAV value but leaves it unverified until independent validation is complete.</span></div>
              {detail.candidates.map((candidate) => {
                const pending = isPending(candidate);
                const actionBusy = busyAction?.endsWith(`:${candidate.id}`) ?? false;
                return <article className="steward-candidate" key={candidate.id}>
                  <div className="steward-candidate-top"><div><div className="eyebrow">SOURCE OBSERVATION #{candidate.id}</div><h4>{candidate.provider_code}</h4></div><span className={`steward-status steward-status-${pending ? "open" : candidate.review_state}`}>{candidate.is_currently_selected ? "currently selected" : candidate.review_state.replace(/_/g, " ")}</span></div>
                  <div className="steward-candidate-metrics">
                    <div><span>NAV VALUE</span><strong>{candidate.nav}</strong></div><div><span>RAW VALUE</span><strong>{candidate.raw_value}</strong></div><div><span>RETRIEVED</span><strong>{new Date(candidate.retrieved_at).toLocaleString()}</strong></div>
                  </div>
                  <div className="steward-provenance">
                    <div><Database size={14}/><span>Archive SHA-256</span><code>{candidate.archive.sha256 || "Unavailable"}</code></div>
                    <div><FileSearch size={14}/><span>Archive size</span><code>{candidate.archive.byte_size === null ? "Unavailable" : `${candidate.archive.byte_size.toLocaleString()} bytes`}</code></div>
                    <div><ArrowDownRight size={14}/><span>Source</span><a href={candidate.source_url} target="_blank" rel="noreferrer">Open provider source</a></div>
                  </div>
                  {pending && <div className="steward-decision">
                    <label htmlFor={`review-reason-${candidate.id}`}>Reviewer rationale</label>
                    <textarea id={`review-reason-${candidate.id}`} value={reason} onChange={(event) => setReason(event.target.value)} placeholder="Explain the evidence used to accept or reject this candidate…" rows={3}/>
                    {pendingCandidates.length > 1 && <p className="steward-hint">Resolve the other {pendingCandidates.length - 1} pending candidate(s) before accepting one value. You can reject this candidate first.</p>}
                    <div className="steward-decision-actions">
                      <button className="steward-reject" onClick={() => void decide(candidate.id, "reject")} disabled={Boolean(busyAction) || reason.trim().length < 10}>{actionBusy && busyAction?.startsWith("reject") ? "Saving…" : <><XCircle size={14}/> Reject candidate</>}</button>
                      <button className="steward-accept" onClick={() => void decide(candidate.id, "accept")} disabled={Boolean(busyAction) || reason.trim().length < 10 || pendingCandidates.length > 1}>{actionBusy && busyAction?.startsWith("accept") ? "Saving…" : <><CheckCircle2 size={14}/> Accept as canonical</>}</button>
                    </div>
                  </div>}
                </article>;
              })}
              <div className="steward-event-history">
                <div className="steward-section-heading"><div><span className="eyebrow">IMMUTABLE AUDIT TRAIL</span><strong>Decision history</strong></div><span>{detail.events.length} events</span></div>
                {detail.events.slice().reverse().map((event) => <div className="steward-event" key={event.id}><div className="steward-event-marker"><Clock3 size={13}/></div><div><strong>{event.event_type.replace(/_/g, " ")}</strong><small>{event.actor_type} · {event.actor_subject} · {new Date(event.occurred_at).toLocaleString()}</small>{event.reason && <p>{event.reason}</p>}</div></div>)}
              </div>
            </>}
        </div>
      </div>
    </section>
  );
}
