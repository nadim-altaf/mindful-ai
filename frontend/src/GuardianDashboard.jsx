import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, friendlyError } from "./api";
import { useAuth } from "./AuthContext";
import { AppShell, Alert, Loading, PageHeading } from "./components";
import { advanceSession, formatDuration, GUARDIAN_STORAGE_KEY, startSession, toggleSession } from "./guardian";

const defaults = {
  social_limit_minutes: 120, warning_threshold_percent: 80, limit_reminders_enabled: true,
  break_reminders_enabled: true, focus_goal_minutes: 60, screen_goal_minutes: 120,
  sleep_goal_hours: 8, break_goal_minutes: 30,
};

export function GuardianDashboard() {
  const { clearSessionAfterDataDeletion } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const deletionHeading = useRef(null);
  const deleteTrigger = useRef(null);
  const cancelDeletion = useRef(null);
  const confirmDeletion = useRef(null);
  const [settings, setSettings] = useState(defaults);
  const [report, setReport] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [journal, setJournal] = useState([]);
  const [goals, setGoals] = useState([]);
  const [goalDraft, setGoalDraft] = useState({ goal_type: "focus_minutes", title: "", target_value: 60, unit: "minutes", period_days: 7 });
  const [privacy, setPrivacy] = useState(null);
  const [consent, setConsent] = useState(null);
  const [journalDeletionIndex, setJournalDeletionIndex] = useState([]);
  const [draft, setDraft] = useState("");
  const [editingId, setEditingId] = useState(null);
  const [editingContent, setEditingContent] = useState("");
  const [assistantDraft, setAssistantDraft] = useState("");
  const [assistantResponse, setAssistantResponse] = useState(null);
  const [session, setSession] = useState(() => JSON.parse(localStorage.getItem("mindful_guardian_active") || "null"));
  const [customMinutes, setCustomMinutes] = useState(25);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [confirmDataDeletion, setConfirmDataDeletion] = useState(false);
  const [deletingData, setDeletingData] = useState(false);
  const [deletionError, setDeletionError] = useState("");

  useEffect(() => {
    if (!loading && location.hash === "#data-deletion") {
      deletionHeading.current?.focus();
      deletionHeading.current?.scrollIntoView?.({ block: "center" });
    }
  }, [loading, location.hash]);
  useEffect(() => {
    if (!confirmDataDeletion) return;
    cancelDeletion.current?.focus();
    return () => deleteTrigger.current?.focus();
  }, [confirmDataDeletion]);
  function handleDeletionKeys(event) {
    if (event.key === "Escape" && !deletingData) {
      event.preventDefault();
      setConfirmDataDeletion(false);
    } else if (event.key === "Tab") {
      const buttons = [cancelDeletion.current, confirmDeletion.current].filter((button) => button && !button.disabled);
      if (!buttons.length) { event.preventDefault(); return; }
      if (event.shiftKey && document.activeElement === buttons[0]) {
        event.preventDefault(); buttons[buttons.length - 1].focus();
      } else if (!event.shiftKey && document.activeElement === buttons[buttons.length - 1]) {
        event.preventDefault(); buttons[0].focus();
      }
    }
  }
  async function load() {
    try {
      const [consentResponse, privacyResponse, deletionResponse] = await Promise.all([
        api.get("/consent"), api.get("/me/privacy"), api.get("/me/journal/deletion-index"),
      ]);
      const nextConsent = consentResponse.data;
      setConsent(nextConsent); setPrivacy(privacyResponse.data); setJournalDeletionIndex(deletionResponse.data);
      const allowed = (purpose) => nextConsent.purposes?.[purpose]?.granted === true;
      const read = (purpose, path) => allowed(purpose) ? api.get(path).then((response) => response.data).catch(() => null) : Promise.resolve(null);
      const [nextSettings, nextReport, nextSessions, nextJournal, nextGoals] = await Promise.all([
        read("device_usage", "/me/guardian/settings"),
        allowed("wellbeing_assessments") && allowed("journal_lifestyle") ? api.get("/me/guardian/report").then((response) => response.data).catch(() => null) : Promise.resolve(null),
        read("journal_lifestyle", "/me/guardian/focus-sessions"),
        read("journal_lifestyle", "/me/journal"),
        read("journal_lifestyle", "/me/goals"),
      ]);
      if (nextSettings) setSettings(nextSettings);
      setReport(nextReport); setSessions(nextSessions || []); setJournal(nextJournal || []); setGoals(nextGoals || []);
    } catch (err) { setError(friendlyError(err)); } finally { setLoading(false); }
  }
  async function requirePurpose(purpose) {
    try {
      const fresh = (await api.get("/consent")).data;
      setConsent(fresh);
      if (fresh.purposes?.[purpose]?.granted === true) return true;
    } catch (err) {
      setError(`Consent status could not be verified, so no request was sent. ${friendlyError(err)}`);
      return false;
    }
    setError(`This cloud feature requires ${purpose.replaceAll("_", " ")} consent. No request was sent. Review your choice in Privacy settings.`);
    return false;
  }
  useEffect(() => { load(); }, []);
  useEffect(() => {
    const timer = window.setInterval(() => setSession((old) => old ? advanceSession(old) : old), 1000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => {
    if (session) localStorage.setItem("mindful_guardian_active", JSON.stringify(session));
    else localStorage.removeItem("mindful_guardian_active");
  }, [session]);

  const current = useMemo(() => session ? advanceSession(session) : null, [session]);
  async function saveSettings(event) {
    event.preventDefault(); if (!await requirePurpose("device_usage")) return; setSaving(true);
    try { const response = await api.put("/me/guardian/settings", settings); setSettings(response.data); setError(""); }
    catch (err) { setError(friendlyError(err)); } finally { setSaving(false); }
  }
  function begin(minutes) { setSession(startSession(minutes)); }
  function pauseResume() { setSession((old) => old ? toggleSession(old) : old); }
  async function finish() {
    const completed = current ? Math.round((current.durationSeconds - current.remainingSeconds) / 60) : 0;
    if (current && completed > 0) {
      if (!await requirePurpose("journal_lifestyle")) { setSession(null); return; }
      try {
        await api.post("/me/guardian/focus-sessions", {
          started_at: new Date(current.startedAt).toISOString(), ended_at: new Date().toISOString(),
          planned_minutes: Math.round(current.durationSeconds / 60), completed_minutes: completed,
          status: current.remainingSeconds === 0 ? "completed" : "stopped",
          break_reminders_enabled: settings.break_reminders_enabled,
        });
        await load();
      } catch (err) { setError(friendlyError(err)); return; }
    }
    setSession(null);
  }
  async function addJournal(event) {
    event.preventDefault(); if (!draft.trim() || !await requirePurpose("journal_lifestyle")) return;
    try { await api.post("/me/journal", { content: draft.trim() }); setDraft(""); await load(); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function addGoal(event) {
    event.preventDefault();
    if (!goalDraft.title.trim() || !await requirePurpose("journal_lifestyle")) return;
    try { await api.post("/me/goals", { ...goalDraft, title: goalDraft.title.trim(), target_value: Number(goalDraft.target_value) }); setGoalDraft({ ...goalDraft, title: "" }); await load(); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function removeGoal(id) {
    try { await api.delete(`/me/goals/${id}`); await load(); } catch (err) { setError(friendlyError(err)); }
  }
  async function removeJournal(id) {
    try { await api.delete(`/me/journal/${id}`); await load(); } catch (err) { setError(friendlyError(err)); }
  }
  async function editJournal(event, id) {
    event.preventDefault(); if (!await requirePurpose("journal_lifestyle")) return;
    try { await api.patch(`/me/journal/${id}`, { content: editingContent }); setEditingId(null); await load(); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function askAssistant(event) {
    event.preventDefault();
    if (!assistantDraft.trim() || !await requirePurpose("cloud_companion")) return;
    try {
      const response = await api.post("/me/assistant", { message: assistantDraft.trim() });
      setAssistantResponse(response.data);
      setAssistantDraft("");
      setError("");
    } catch (err) { setError(friendlyError(err)); }
  }
  async function deleteMyData() {
    if (deletingData) return;
    setDeletingData(true);
    setDeletionError("");
    try {
      const response = await api.delete("/me/data");
      if (response.data?.deleted !== true) {
        setDeletionError("The server did not confirm deletion. Your local data and session were kept. Please retry.");
        return;
      }
      localStorage.removeItem("mindful_guardian_active");
      localStorage.removeItem(GUARDIAN_STORAGE_KEY);
      setSession(null);
      clearSessionAfterDataDeletion();
      navigate("/login", { replace: true });
    } catch (err) {
      if (err.response?.status === 401) {
        setDeletionError("Your session has expired. The server did not confirm deletion. Sign in again to retry.");
      } else if (!err.response) {
        setDeletionError("The service could not confirm the result. Your local data and session were kept; reconnect and retry.");
      } else {
        setDeletionError("The server could not confirm deletion. Your local data and session were kept; please retry.");
      }
    } finally {
      setDeletingData(false);
    }
  }
  if (loading) return <AppShell><Loading /></AppShell>;
  return <AppShell>
    <PageHeading eyebrow="DIGITAL WELLBEING" title="Guardian dashboard" description="Private goals, focus history, and transparent wellbeing support. Device screen-time remains unavailable until native integration is connected." />
    {error && <Alert>{error}</Alert>}
    {consent && <p className="mb-4 rounded-xl bg-amber-50 p-4 text-sm text-amber-900">Cloud features are independently controlled by your privacy choices. Local focus timing remains available. <Link className="font-semibold underline" to="/consent">Review consent settings</Link>.</p>}
    <div className="grid gap-6 lg:grid-cols-3">
      <section className="card lg:col-span-2" aria-labelledby="focus-heading">
        <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 id="focus-heading" className="text-xl font-bold">Focus mode</h2><p className="mt-1 text-sm text-slate-600">A timer and reminder, not app blocking.</p></div><span className="rounded-full bg-sky px-3 py-1 text-xs font-semibold text-teal">Local timer + saved history</span></div>
        {current ? <div className="mt-8 text-center"><p className="text-6xl font-bold tracking-tight text-teal">{formatDuration(current.remainingSeconds)}</p><p className="mt-2 capitalize text-slate-500">{current.status}</p><div className="mt-6 flex justify-center gap-3"><button className="button-primary" onClick={pauseResume}>{current.status === "running" ? "Pause" : "Resume"}</button><button className="button-secondary" onClick={finish}>Finish</button></div></div>
          : <div className="mt-6"><div className="grid grid-cols-3 gap-3">{[25, 45, 60].map((minutes) => <button className="button-secondary" key={minutes} onClick={() => begin(minutes)}>{minutes} min</button>)}</div><div className="mt-4 flex gap-2"><input className="input" type="number" min="1" max="240" value={customMinutes} onChange={(e) => setCustomMinutes(Number(e.target.value))} aria-label="Custom focus minutes" /><button className="button-primary" onClick={() => begin(customMinutes)}>Start custom</button></div></div>}
        <p className="mt-6 text-xs text-slate-500">Break reminders are saved as a preference. Browser notifications still depend on browser permission and are not required for the timer.</p>
      </section>
      <section className="card" aria-labelledby="today-heading"><h2 id="today-heading" className="text-xl font-bold">This week</h2><p className="mt-5 text-4xl font-bold text-teal">{report?.focus_minutes || 0}<span className="ml-2 text-base font-medium text-slate-500">focus minutes</span></p><p className="mt-2 text-sm text-slate-600">{report?.focus_sessions || 0} completed or stopped sessions</p><p className="mt-5 text-sm text-slate-600">Goal progress: <strong>{Math.min(100, Math.round(((report?.focus_minutes || 0) / settings.focus_goal_minutes) * 100))}%</strong> of your daily goal reference.</p></section>
    </div>
    <div className="mt-6 grid gap-6 lg:grid-cols-2">
      <section className="card" aria-labelledby="assistant-heading">
        <h2 id="assistant-heading" className="text-xl font-bold">Wellbeing assistant</h2>
        <p className="mt-1 text-sm text-slate-600">Supportive habit ideas based only on your consented records. It does not replace human support.</p>
        <form className="mt-5 space-y-3" onSubmit={askAssistant}>
          <label className="sr-only" htmlFor="assistant-message">Ask the wellbeing assistant</label>
          <textarea id="assistant-message" className="input min-h-24 w-full" value={assistantDraft} onChange={(event) => setAssistantDraft(event.target.value)} placeholder="What would help me focus or rest today?" maxLength={1000} />
          <button className="button-primary" type="submit" disabled={!assistantDraft.trim() || consent?.purposes?.cloud_companion?.granted !== true}>Ask for ideas</button>
        </form>
        {consent?.purposes?.cloud_companion?.granted !== true && <p className="mt-3 text-sm text-amber-800">Cloud Companion requires its separate consent. Your message will not be sent. <Link to="/consent" className="underline">Review consent</Link>.</p>}
        {assistantResponse && <div className={`mt-4 rounded-xl p-4 text-sm ${assistantResponse.safety_escalation ? "bg-rose-50 text-rose-800" : "bg-sky text-slate-700"}`} role="status">
          <p>{assistantResponse.response}</p>
          {assistantResponse.safety_escalation && <p className="mt-2 font-semibold">No message was sent automatically. Please contact a trusted person or campus support now.</p>}
        </div>}
      </section>
      <form className="card" onSubmit={saveSettings}><h2 className="text-xl font-bold">Goals and reminders</h2><p className="mt-1 text-sm text-slate-600">These are personal settings, not clinical targets.</p><div className="mt-5 grid gap-4 sm:grid-cols-2">{[
        ["focus_goal_minutes", "Focus goal (minutes)", 1, 1440], ["social_limit_minutes", "Social-media limit (minutes)", 1, 1440],
        ["warning_threshold_percent", "Warning threshold (%)", 1, 99], ["sleep_goal_hours", "Sleep routine goal (hours)", 1, 24],
        ["break_goal_minutes", "Break goal (minutes)", 1, 1440],
      ].map(([key, label, min, max]) => <label className="text-sm font-semibold" key={key}>{label}<input className="input mt-2" type="number" min={min} max={max} step={key === "sleep_goal_hours" ? "0.5" : "1"} value={settings[key]} onChange={(e) => setSettings({ ...settings, [key]: Number(e.target.value) })} /></label>)}</div><label className="mt-5 flex gap-3 text-sm"><input type="checkbox" checked={settings.limit_reminders_enabled} onChange={(e) => setSettings({ ...settings, limit_reminders_enabled: e.target.checked })} />Enable limit-reached reminders</label><label className="mt-3 flex gap-3 text-sm"><input type="checkbox" checked={settings.break_reminders_enabled} onChange={(e) => setSettings({ ...settings, break_reminders_enabled: e.target.checked })} />Enable break reminders</label><button className="button-primary mt-6" disabled={saving || consent?.purposes?.device_usage?.granted !== true}>{saving ? "Saving…" : "Save preferences"}</button>{consent?.purposes?.device_usage?.granted !== true && <p className="mt-3 text-sm text-amber-800">Saving cloud usage settings requires device-usage consent. <Link to="/consent" className="underline">Review consent</Link>.</p>}</form>
      <section className="card"><h2 className="text-xl font-bold">Screen-time status</h2><div className="mt-5 rounded-2xl bg-amber-50 p-4 text-sm leading-6 text-amber-900"><strong>Not connected</strong><p className="mt-1">Actual device usage and remaining social-media time cannot be read by this web app. No estimate is shown. A future Android client will require explicit Usage Access permission.</p></div><p className="mt-5 text-sm text-slate-600">Configured limit: <strong>{settings.social_limit_minutes} minutes/day</strong>. Warning at <strong>{settings.warning_threshold_percent}%</strong>.</p></section>
    </div>
    <div className="mt-6 grid gap-6 lg:grid-cols-2">
      <section className="card" aria-labelledby="personal-goals-heading"><h2 id="personal-goals-heading" className="text-xl font-bold">Personal goals</h2><p className="mt-1 text-sm text-slate-600">Progress is calculated from your actual saved records.</p><form className="mt-5 grid gap-3 sm:grid-cols-2" onSubmit={addGoal}><input className="input sm:col-span-2" placeholder="Goal title" value={goalDraft.title} onChange={(e) => setGoalDraft({ ...goalDraft, title: e.target.value })} maxLength="160" aria-label="Goal title" /><select className="input" value={goalDraft.goal_type} onChange={(e) => setGoalDraft({ ...goalDraft, goal_type: e.target.value })}><option value="focus_minutes">Focus minutes</option><option value="focus_sessions">Focus sessions</option><option value="sleep_hours">Average sleep hours</option></select><input className="input" type="number" min="1" value={goalDraft.target_value} onChange={(e) => setGoalDraft({ ...goalDraft, target_value: e.target.value })} aria-label="Goal target" /><button className="button-primary sm:col-span-2" disabled={!goalDraft.title.trim() || consent?.purposes?.journal_lifestyle?.granted !== true}>Add goal</button></form><p className="mt-3 text-sm text-amber-800">{consent?.purposes?.journal_lifestyle?.granted !== true && "Viewing and creating goals requires journal and lifestyle consent."}</p><div className="mt-5 space-y-3">{goals.length ? goals.map((goal) => <div className="rounded-xl border border-slate-200 p-4" key={goal.id}><div className="flex items-start justify-between gap-3"><div><strong>{goal.title}</strong><p className="text-xs text-slate-500">{goal.progress_value} / {goal.target_value} {goal.unit} over {goal.period_days} days</p></div><button className="text-xs font-semibold text-rose-600" onClick={() => removeGoal(goal.id)}>Remove</button></div><div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-teal" style={{ width: `${goal.progress_percent}%` }} /></div><p className="mt-2 text-xs text-slate-600">{goal.completed ? "Completed — well done." : `${goal.progress_percent}% complete. Keep going at your own pace.`}</p></div>) : <p className="text-sm text-slate-500">No goals yet. Add one that feels realistic and useful.</p>}</div></section>
      <section className="card"><h2 className="text-xl font-bold">Weekly wellbeing report</h2><p className="mt-2 text-sm text-slate-600">{report?.message}</p><div className="mt-5 grid grid-cols-2 gap-3 text-sm"><div className="rounded-xl bg-sky p-4"><strong>{report?.check_ins || 0}</strong><span className="block text-slate-600">check-ins this week</span></div><div className="rounded-xl bg-sky p-4"><strong>{report?.previous_check_ins || 0}</strong><span className="block text-slate-600">previous period</span></div></div>{report?.changes_available && <p className="mt-4 text-sm text-slate-600">Reported PHQ-9 change: <strong>{report.phq9_change}</strong>; GAD-7 change: <strong>{report.gad7_change}</strong>. These are reported-score changes, not causal effects.</p>}</section>
      <section className="card"><h2 className="text-xl font-bold">Private journal</h2><p className="mt-1 text-sm text-slate-600">Stored for you only. Journal text is not sent to the ML pipeline or an external AI provider.</p><form className="mt-5" onSubmit={addJournal}><textarea className="input min-h-24" value={draft} onChange={(e) => setDraft(e.target.value)} maxLength="10000" placeholder="Write a private reflection…" aria-label="Private journal entry" /><button className="button-primary mt-3" disabled={!draft.trim() || consent?.purposes?.journal_lifestyle?.granted !== true}>Save entry</button></form><p className="mt-3 text-sm text-amber-800">{consent?.purposes?.journal_lifestyle?.granted !== true && "Journal viewing and creation require journal and lifestyle consent. You can delete existing entries using their dates in this list."}</p><div className="mt-5 space-y-3">{journal.length ? journal.slice(0, 5).map((entry) => <article className="rounded-xl border border-slate-200 p-3" key={entry.id}>{editingId === entry.id ? <form onSubmit={(event) => editJournal(event, entry.id)}><textarea className="input min-h-20" value={editingContent} onChange={(event) => setEditingContent(event.target.value)} maxLength="10000" aria-label="Edit journal entry" /><div className="mt-2 flex gap-2"><button className="button-primary" type="submit">Save edit</button><button className="button-secondary" type="button" onClick={() => setEditingId(null)}>Cancel</button></div></form> : <><p className="whitespace-pre-wrap text-sm">{entry.content}</p><div className="mt-2 flex gap-3"><button className="text-xs font-semibold text-teal" onClick={() => { setEditingId(entry.id); setEditingContent(entry.content); }}>Edit</button><button className="text-xs font-semibold text-rose-600" onClick={() => removeJournal(entry.id)}>Delete</button></div></>}</article>) : consent?.purposes?.journal_lifestyle?.granted === true ? <p className="mt-4 text-sm text-slate-500">No journal entries yet.</p> : journalDeletionIndex.map((entry) => <div className="flex items-center justify-between rounded-xl border p-3 text-sm" key={entry.id}><span>Stored journal entry updated {new Date(entry.updated_at).toLocaleString()}</span><button className="text-xs font-semibold text-rose-600" onClick={() => removeJournal(entry.id)}>Delete</button></div>)}</div></section>
    </div>
    <section className="card mt-6" aria-labelledby="privacy-heading">
      <h2 id="privacy-heading" className="text-xl font-bold">Privacy dashboard</h2>
      <p className="mt-2 text-sm text-slate-600">You control whether this personal workspace can store wellbeing data.</p>
      <div className="mt-5 grid gap-3 sm:grid-cols-3 text-sm">
        <div className="rounded-xl bg-sky p-4"><strong>{privacy?.consent_active ? "Some purposes active" : "No purpose active"}</strong><span className="block text-slate-600">cloud consent</span></div>
        <div className="rounded-xl bg-sky p-4"><strong>Not connected</strong><span className="block text-slate-600">device usage access</span></div>
        <div className="rounded-xl bg-sky p-4"><strong>{privacy?.stored_data?.length || 0}</strong><span className="block text-slate-600">data categories stored</span></div>
      </div>
      <p className="mt-4 text-xs text-slate-500">Withdrawal prevents future use under the selected purpose. Stored records remain until you request their deletion. Counselors do not receive journal entries or personal goal settings.</p>
      <Link to="/consent" className="button-secondary mt-4 inline-block">Manage privacy choices</Link>
      <div className="mt-6 border-t border-slate-200 pt-5">
        <h3 id="data-deletion" ref={deletionHeading} tabIndex={-1} className="font-semibold text-rose-800">Delete my stored data</h3>
        <p className="mt-2 text-sm text-slate-600">This removes your saved check-ins and predictions, journal and lifestyle records, goals, planner items, focus history, usage summaries, consent records, and active counselor assignments. Your login account and basic identity remain so the deletion request can be audited; you can sign in again, but consent will be off.</p>
        <p className="mt-2 text-xs text-slate-500">The deletion audit record and revoked assignment history may be retained for security and accountability. The server must confirm deletion before this browser clears its session and local focus data.</p>
        {deletionError && !confirmDataDeletion && <p className="mt-3 text-sm text-rose-700" role="alert">{deletionError}</p>}
        <button ref={deleteTrigger} className="button-secondary mt-4 border-rose-300 text-rose-800" type="button" onClick={() => { setDeletionError(""); setConfirmDataDeletion(true); }}>Delete my data</button>
      </div>
    </section>
    {confirmDataDeletion && <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
      <section className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl" role="alertdialog" aria-modal="true" aria-labelledby="delete-confirm-title" aria-describedby="delete-confirm-description" onKeyDown={handleDeletionKeys}>
        <h2 id="delete-confirm-title" className="text-xl font-bold text-rose-800">Confirm data deletion</h2>
        <p id="delete-confirm-description" className="mt-3 text-sm leading-6 text-slate-700">Your saved wellbeing and planning records will be permanently deleted. Your account itself will remain. This cannot be undone.</p>
        {deletionError && <p className="mt-3 text-sm text-rose-700" role="alert">{deletionError}</p>}
        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <button ref={cancelDeletion} className="button-secondary" type="button" disabled={deletingData} onClick={() => setConfirmDataDeletion(false)}>Cancel</button>
          <button ref={confirmDeletion} className="button-primary bg-rose-700 hover:bg-rose-800" type="button" disabled={deletingData} onClick={deleteMyData}>{deletingData ? "Requesting deletion…" : "Permanently delete data"}</button>
        </div>
      </section>
    </div>}
  </AppShell>;
}
