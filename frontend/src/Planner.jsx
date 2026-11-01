import { useEffect, useState } from "react";
import { api, friendlyError } from "./api";
import { Alert, AppShell, Loading, PageHeading } from "./components";

const emptyTask = { title: "", description: "", due_at: "", estimated_minutes: 30, priority: "medium", status: "pending" };
const today = () => new Date().toISOString().slice(0, 10);

export function Planner() {
  const [tasks, setTasks] = useState([]);
  const [plan, setPlan] = useState(null);
  const [distractions, setDistractions] = useState([]);
  const [preferences, setPreferences] = useState({ available_start: "09:00", available_end: "17:00", break_minutes: 10, commitments: [] });
  const [task, setTask] = useState(emptyTask);
  const [distraction, setDistraction] = useState({ category: "social_media", note: "" });
  const [planDate, setPlanDate] = useState(today());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    try {
      const [tasksResponse, preferencesResponse, distractionsResponse] = await Promise.all([
        api.get("/me/planner/tasks"), api.get("/me/planner/preferences"), api.get("/me/planner/distractions"),
      ]);
      setTasks(tasksResponse.data); setPreferences(preferencesResponse.data); setDistractions(distractionsResponse.data);
    } catch (err) { setError(friendlyError(err)); } finally { setLoading(false); }
  }
  useEffect(() => { load(); }, []);

  async function createTask(event) {
    event.preventDefault();
    if (!task.title.trim()) return;
    try {
      await api.post("/me/planner/tasks", { ...task, title: task.title.trim(), due_at: task.due_at ? new Date(task.due_at).toISOString() : null, estimated_minutes: Number(task.estimated_minutes) });
      setTask(emptyTask); await load();
    } catch (err) { setError(friendlyError(err)); }
  }
  async function updateStatus(id, status) {
    const existing = tasks.find((item) => item.id === id);
    try { await api.patch(`/me/planner/tasks/${id}`, { ...existing, status, due_at: existing.due_at }); await load(); }
    catch (err) { setError(friendlyError(err)); }
  }
  async function removeTask(id) {
    try { await api.delete(`/me/planner/tasks/${id}`); await load(); } catch (err) { setError(friendlyError(err)); }
  }
  async function savePreferences(event) {
    event.preventDefault();
    try { await api.put("/me/planner/preferences", preferences); setError(""); } catch (err) { setError(friendlyError(err)); }
  }
  async function generatePlan(event) {
    event.preventDefault();
    try { const response = await api.post("/me/planner/plan", { plan_date: planDate }); setPlan(response.data); } catch (err) { setError(friendlyError(err)); }
  }
  async function addDistraction(event) {
    event.preventDefault();
    try { await api.post("/me/planner/distractions", distraction); setDistraction({ category: "social_media", note: "" }); await load(); } catch (err) { setError(friendlyError(err)); }
  }
  if (loading) return <AppShell><Loading /></AppShell>;
  return <AppShell>
    <PageHeading eyebrow="STUDY-LIFE BALANCE" title="Study planner" description="A transparent scheduling tool. It uses deterministic rules, not an opaque AI system, and you can always override the result." />
    {error && <Alert>{error}</Alert>}
    <div className="grid gap-6 lg:grid-cols-3">
      <section className="card lg:col-span-2" aria-labelledby="tasks-heading"><div className="flex flex-wrap justify-between gap-3"><div><h2 id="tasks-heading" className="text-xl font-bold">Tasks</h2><p className="mt-1 text-sm text-slate-600">Urgency is based on priority, then deadline.</p></div><span className="text-sm text-slate-500">{tasks.filter((item) => item.status !== "completed").length} open</span></div><form className="mt-5 grid gap-3 sm:grid-cols-2" onSubmit={createTask}><input className="input sm:col-span-2" placeholder="Task title" value={task.title} onChange={(e) => setTask({ ...task, title: e.target.value })} maxLength="160" aria-label="Task title" /><textarea className="input sm:col-span-2 min-h-20" placeholder="Optional description" value={task.description} onChange={(e) => setTask({ ...task, description: e.target.value })} maxLength="5000" aria-label="Task description" /><input className="input" type="datetime-local" value={task.due_at} onChange={(e) => setTask({ ...task, due_at: e.target.value })} aria-label="Task deadline" /><input className="input" type="number" min="5" max="1440" value={task.estimated_minutes} onChange={(e) => setTask({ ...task, estimated_minutes: e.target.value })} aria-label="Estimated minutes" /><select className="input" value={task.priority} onChange={(e) => setTask({ ...task, priority: e.target.value })} aria-label="Task priority"><option value="high">High priority</option><option value="medium">Medium priority</option><option value="low">Low priority</option></select><button className="button-primary">Add task</button></form><div className="mt-6 space-y-3">{tasks.length ? tasks.map((item) => <article className={`rounded-xl border p-4 ${item.overdue ? "border-rose-300 bg-rose-50" : "border-slate-200"}`} key={item.id}><div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="font-semibold">{item.title}</h3>{item.description && <p className="mt-1 text-sm text-slate-600">{item.description}</p>}<p className="mt-2 text-xs text-slate-500">{item.estimated_minutes} min · {item.priority} priority · {item.due_at ? `Due ${new Date(item.due_at).toLocaleString()}` : "No deadline"}</p>{item.overdue && <p className="mt-1 text-xs font-semibold text-rose-700">Overdue — revise the deadline or plan.</p>}</div><div className="flex gap-2"><select className="rounded-lg border border-slate-200 px-2 py-1 text-xs" value={item.status} onChange={(e) => updateStatus(item.id, e.target.value)} aria-label={`Status for ${item.title}`}><option value="pending">Pending</option><option value="in_progress">In progress</option><option value="completed">Completed</option></select><button className="text-xs font-semibold text-rose-600" onClick={() => removeTask(item.id)}>Delete</button></div></div></article>) : <p className="rounded-xl bg-sky p-4 text-sm text-slate-600">No tasks yet. Add a realistic task to generate a plan.</p>}</div></section>
      <section className="card" aria-labelledby="preferences-heading"><h2 id="preferences-heading" className="text-xl font-bold">Available time</h2><p className="mt-1 text-sm text-slate-600">The planner will not schedule outside this window.</p><form className="mt-5 space-y-4" onSubmit={savePreferences}><label className="block text-sm font-semibold">Start<input className="input mt-2" type="time" value={preferences.available_start} onChange={(e) => setPreferences({ ...preferences, available_start: e.target.value })} /></label><label className="block text-sm font-semibold">End<input className="input mt-2" type="time" value={preferences.available_end} onChange={(e) => setPreferences({ ...preferences, available_end: e.target.value })} /></label><label className="block text-sm font-semibold">Break between tasks (minutes)<input className="input mt-2" type="number" min="0" max="60" value={preferences.break_minutes} onChange={(e) => setPreferences({ ...preferences, break_minutes: Number(e.target.value) })} /></label><button className="button-secondary">Save available time</button></form><p className="mt-5 text-xs text-slate-500">Sleep and personal commitments should be represented by narrowing this window. Detailed recurring commitments can be added to the backend preference API.</p></section>
    </div>
    <div className="mt-6 grid gap-6 lg:grid-cols-2">
      <section className="card"><div className="flex flex-wrap items-end justify-between gap-3"><div><h2 className="text-xl font-bold">Daily plan</h2><p className="mt-1 text-sm text-slate-600">Each decision includes a reason. Unscheduled work is never hidden.</p></div><form className="flex gap-2" onSubmit={generatePlan}><input className="input" type="date" value={planDate} onChange={(e) => setPlanDate(e.target.value)} /><button className="button-primary">Generate</button></form></div>{plan ? <div className="mt-5 space-y-3">{plan.blocks.map((block) => <div className="rounded-xl bg-sky p-4" key={`${block.task_id}-${block.start}`}><strong>{block.title}</strong><p className="text-sm">{new Date(block.start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} – {new Date(block.end).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</p><p className="mt-1 text-xs text-slate-600">{block.reason}</p></div>)}{plan.unscheduled.length > 0 && <div className="rounded-xl bg-rose-50 p-4 text-sm text-rose-800"><strong>Does not fit</strong>{plan.unscheduled.map((item) => <p className="mt-1" key={item.task_id}>{item.title}: {item.reason}</p>)}</div>}{!plan.blocks.length && !plan.unscheduled.length && <p className="text-sm text-slate-500">No open tasks to schedule.</p>}</div> : <p className="mt-6 text-sm text-slate-500">Choose a date and generate a plan when you are ready.</p>}</section>
      <section className="card"><h2 className="text-xl font-bold">Distraction log</h2><p className="mt-1 text-sm text-slate-600">Private interruption notes help you notice patterns; they are not sent to the ML service.</p><form className="mt-5 flex gap-2" onSubmit={addDistraction}><select className="input" value={distraction.category} onChange={(e) => setDistraction({ ...distraction, category: e.target.value })} aria-label="Distraction category"><option value="social_media">Social media</option><option value="notifications">Notifications</option><option value="tiredness">Tiredness</option><option value="other">Other</option></select><input className="input" placeholder="Optional note" value={distraction.note} onChange={(e) => setDistraction({ ...distraction, note: e.target.value })} maxLength="500" /><button className="button-primary">Log</button></form><div className="mt-5 space-y-2">{distractions.slice(0, 7).map((item) => <p className="rounded-lg bg-slate-50 p-3 text-sm" key={item.id}><strong>{item.category.replace("_", " ")}</strong> · {new Date(item.occurred_at).toLocaleString()}{item.note && <span className="block text-slate-600">{item.note}</span>}</p>)}{!distractions.length && <p className="text-sm text-slate-500">No interruptions logged this week.</p>}</div></section>
    </div>
  </AppShell>;
}
