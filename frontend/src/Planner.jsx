import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, friendlyError } from "./api";
import { Alert, AppShell, Loading, PageHeading } from "./components";

const emptyTask = { title: "", description: "", due_at: "", estimated_minutes: 30, priority: "medium", status: "pending" };
const today = () => new Date().toISOString().slice(0, 10);
const emptyDeletionIndex = { tasks: [], distractions: [], focus_sessions: [], goals: [] };

export function Planner() {
  const [tasks, setTasks] = useState([]);
  const [plan, setPlan] = useState(null);
  const [distractions, setDistractions] = useState([]);
  const [preferences, setPreferences] = useState({ available_start: "09:00", available_end: "17:00", break_minutes: 10, commitments: [] });
  const [task, setTask] = useState(emptyTask);
  const [distraction, setDistraction] = useState({ category: "social_media", note: "" });
  const [planDate, setPlanDate] = useState(today());
  const [consent, setConsent] = useState(null);
  const [deletionIndex, setDeletionIndex] = useState(emptyDeletionIndex);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const allowed = consent?.purposes?.journal_lifestyle?.granted === true;

  async function load() {
    setLoading(true);
    try {
      const [consentResponse, indexResponse] = await Promise.all([
        api.get("/consent"), api.get("/me/planner/deletion-index"),
      ]);
      const currentConsent = consentResponse.data;
      setConsent(currentConsent);
      setDeletionIndex(indexResponse.data);
      if (currentConsent.purposes?.journal_lifestyle?.granted !== true) {
        setTasks([]); setDistractions([]); setPlan(null);
        setError("");
        return;
      }
      const [tasksResult, preferencesResult, distractionsResult] = await Promise.allSettled([
        api.get("/me/planner/tasks"), api.get("/me/planner/preferences"), api.get("/me/planner/distractions"),
      ]);
      if (tasksResult.status === "fulfilled") setTasks(tasksResult.value.data);
      if (preferencesResult.status === "fulfilled") setPreferences(preferencesResult.value.data);
      if (distractionsResult.status === "fulfilled") setDistractions(distractionsResult.value.data);
      const failed = [tasksResult, preferencesResult, distractionsResult].find((result) => result.status === "rejected");
      if (failed) setError(friendlyError(failed.reason));
      else setError("");
    } catch (err) {
      setError(friendlyError(err));
    } finally { setLoading(false); }
  }
  useEffect(() => { load(); }, []);

  async function requireConsent() {
    try {
      const fresh = (await api.get("/consent")).data;
      setConsent(fresh);
      if (fresh.purposes?.journal_lifestyle?.granted === true) return true;
    } catch (err) {
      setError(`Consent status could not be verified, so no request was sent. ${friendlyError(err)}`);
      return false;
    }
    setError("Planner cloud features require mood journal and lifestyle consent. No request was sent. Review your choice in Privacy settings.");
    return false;
  }

  async function createTask(event) {
    event.preventDefault();
    if (!task.title.trim() || !await requireConsent()) return;
    try {
      await api.post("/me/planner/tasks", { ...task, title: task.title.trim(), due_at: task.due_at ? new Date(task.due_at).toISOString() : null, estimated_minutes: Number(task.estimated_minutes) });
      setTask(emptyTask); await load();
    } catch (err) { setError(friendlyError(err)); }
  }
  async function updateStatus(id, status) {
    if (!await requireConsent()) return;
    const existing = tasks.find((item) => item.id === id);
    try { await api.patch(`/me/planner/tasks/${id}`, { ...existing, status, due_at: existing.due_at }); await load(); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function deleteRecord(kind, id) {
    const routes = { tasks: `/me/planner/tasks/${id}`, distractions: `/me/planner/distractions/${id}`, focus_sessions: `/me/guardian/focus-sessions/${id}`, goals: `/me/goals/${id}` };
    try { await api.delete(routes[kind]); await load(); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function savePreferences(event) {
    event.preventDefault(); if (!await requireConsent()) return;
    try { await api.put("/me/planner/preferences", preferences); setError(""); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function generatePlan(event) {
    event.preventDefault(); if (!await requireConsent()) return;
    try { const response = await api.post("/me/planner/plan", { plan_date: planDate }); setPlan(response.data); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function addDistraction(event) {
    event.preventDefault(); if (!await requireConsent()) return;
    try { await api.post("/me/planner/distractions", distraction); setDistraction({ category: "social_media", note: "" }); await load(); }
    catch (err) { setError(friendlyError(err)); }
  }

  if (loading) return <AppShell><Loading /></AppShell>;
  return <AppShell>
    <PageHeading eyebrow="STUDY-LIFE BALANCE" title="Study planner" description="A transparent scheduling tool. It uses deterministic rules, not an opaque AI system, and you can always override the result." />
    {error && <Alert>{error}</Alert>}
    {!allowed && <div className="mb-5 rounded-xl bg-amber-50 p-4 text-sm text-amber-900" role="status">Planner cloud features are disabled until you explicitly grant mood journal and lifestyle consent. No task, preference, or distraction data is requested or sent. <Link to="/consent" className="font-semibold underline">Review privacy choices</Link>.</div>}
    {allowed ? <div className="grid gap-6 lg:grid-cols-3">
      <section className="card lg:col-span-2"><h2 className="text-xl font-bold">Tasks</h2><form className="mt-5 grid gap-3 sm:grid-cols-2" onSubmit={createTask}><input className="input sm:col-span-2" placeholder="Task title" value={task.title} onChange={(e) => setTask({ ...task, title: e.target.value })} maxLength="160" aria-label="Task title" /><textarea className="input sm:col-span-2 min-h-20" placeholder="Optional description" value={task.description} onChange={(e) => setTask({ ...task, description: e.target.value })} maxLength="5000" aria-label="Task description" /><input className="input" type="datetime-local" value={task.due_at} onChange={(e) => setTask({ ...task, due_at: e.target.value })} aria-label="Task deadline" /><input className="input" type="number" min="5" max="1440" value={task.estimated_minutes} onChange={(e) => setTask({ ...task, estimated_minutes: e.target.value })} aria-label="Estimated minutes" /><select className="input" value={task.priority} onChange={(e) => setTask({ ...task, priority: e.target.value })} aria-label="Task priority"><option value="high">High priority</option><option value="medium">Medium priority</option><option value="low">Low priority</option></select><button className="button-primary">Add task</button></form><div className="mt-6 space-y-3">{tasks.map((item) => <article className="rounded-xl border p-4" key={item.id}><h3 className="font-semibold">{item.title}</h3>{item.description && <p className="text-sm text-slate-600">{item.description}</p>}<div className="mt-2 flex gap-2"><select value={item.status} onChange={(event) => updateStatus(item.id, event.target.value)} aria-label={`Status for ${item.title}`}><option value="pending">Pending</option><option value="in_progress">In progress</option><option value="completed">Completed</option></select><button className="text-sm text-rose-700" onClick={() => deleteRecord("tasks", item.id)}>Delete</button></div></article>)}</div></section>
      <section className="card"><h2 className="text-xl font-bold">Available time</h2><form className="mt-5 space-y-4" onSubmit={savePreferences}><label>Start<input className="input mt-2" type="time" value={preferences.available_start} onChange={(e) => setPreferences({ ...preferences, available_start: e.target.value })} /></label><label className="block">End<input className="input mt-2" type="time" value={preferences.available_end} onChange={(e) => setPreferences({ ...preferences, available_end: e.target.value })} /></label><label className="block">Break between tasks<input className="input mt-2" type="number" value={preferences.break_minutes} onChange={(e) => setPreferences({ ...preferences, break_minutes: Number(e.target.value) })} /></label><button className="button-secondary">Save available time</button></form></section>
      <section className="card"><h2 className="text-xl font-bold">Daily plan</h2><form className="mt-3 flex gap-2" onSubmit={generatePlan}><input className="input" type="date" value={planDate} onChange={(e) => setPlanDate(e.target.value)} /><button className="button-primary">Generate</button></form>{plan && <div className="mt-4 space-y-2">{plan.blocks.map((block) => <p key={`${block.task_id}-${block.start}`}>{block.title} · {new Date(block.start).toLocaleTimeString()}</p>)}</div>}</section>
      <section className="card"><h2 className="text-xl font-bold">Distraction log</h2><form className="mt-3 flex gap-2" onSubmit={addDistraction}><select value={distraction.category} onChange={(e) => setDistraction({ ...distraction, category: e.target.value })}><option value="social_media">Social media</option><option value="notifications">Notifications</option><option value="tiredness">Tiredness</option><option value="other">Other</option></select><input className="input" placeholder="Optional note" value={distraction.note} onChange={(e) => setDistraction({ ...distraction, note: e.target.value })} /><button className="button-primary">Log</button></form>{distractions.map((item) => <p className="mt-2" key={item.id}>{item.category} <button className="text-rose-700" onClick={() => deleteRecord("distractions", item.id)}>Delete</button></p>)}</section>
    </div> : <section className="card"><h2 className="text-xl font-bold">Delete stored planner records</h2><p className="mt-2 text-sm text-slate-600">Only record type, ID, and date are shown so you can delete owned records without reopening their contents or restoring collection consent.</p>{Object.entries(deletionIndex).map(([kind, rows]) => rows.map((row) => <div className="mt-3 flex items-center justify-between rounded-lg border p-3 text-sm" key={`${kind}-${row.id}`}><span>{kind.replaceAll("_", " ")} · {new Date(row.updated_at || row.occurred_at || row.started_at || row.created_at).toLocaleString()}</span><button className="text-rose-700" onClick={() => deleteRecord(kind, row.id)}>Delete</button></div>))}</section>}
  </AppShell>;
}
