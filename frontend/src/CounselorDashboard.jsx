import { lazy, Suspense, useEffect, useState } from "react";
import { api } from "./api";
import { AppShell, PageHeading, RiskBadge } from "./components";

const CounselorCharts = lazy(() => import("./CounselorCharts"));

export default function CounselorDashboard() {
  const [rows, setRows] = useState([]);
  const [risk, setRisk] = useState("");
  const [selected, setSelected] = useState(null);
  const [filter, setFilter] = useState("");
  const load = () => api.get("/counselor/students", { params: risk ? { risk } : {} }).then((r) => setRows(r.data));
  useEffect(load, [risk]);
  const distribution = rows.length
    ? ["Low", "Moderate", "High"].map((level) => ({
      level,
      count: rows.filter((row) => [row.stress_risk, row.anxiety_risk, row.depression_risk].includes(level)).length,
    }))
    : [];
  const trend = rows.length
    ? rows.slice(0, 8).map((row, index) => ({
      name: `Check-in ${index + 1}`,
      high: [row.stress_risk, row.anxiety_risk, row.depression_risk].filter((level) => level === "High").length,
    }))
    : [];
  const visible = rows.filter((row) => row.student_id.toLowerCase().includes(filter.toLowerCase()));
  const highCount = rows.length
    ? rows.filter((row) => [row.stress_risk, row.anxiety_risk, row.depression_risk].includes("High")).length
    : null;

  return <AppShell>
    <PageHeading
      eyebrow="COUNSELOR SPACE"
      title="Student support overview"
      description="Review consented records thoughtfully. No outreach is triggered automatically."
      action={<select className="input w-auto" value={risk} onChange={(event) => setRisk(event.target.value)}>
        <option value="">All approved indicators</option><option>High</option><option>Moderate</option><option>Low</option>
      </select>}
    />
    {rows.length === 0 && <div role="status" className="card mb-6">
      <h2 className="font-semibold">No approved individual indicators are available</h2>
      <p className="mt-2 text-sm leading-6 text-slate-600">The current model artifacts lack verified provenance and governance approval. The dashboard does not show risk counts or student risk claims while this remains unresolved.</p>
    </div>}
    <Suspense fallback={<div className="card mb-6" role="status">Loading counselor visual summaries…</div>}>
      <CounselorCharts distribution={distribution} trend={trend} hasRows={rows.length > 0} highCount={highCount} />
    </Suspense>
    <div className="card overflow-x-auto">
      <div className="mb-4 flex flex-wrap justify-between gap-3">
        <h2 className="font-bold">Students with approved model indicators</h2>
        <input className="input max-w-xs" placeholder="Filter pseudonymous ID" value={filter} onChange={(event) => setFilter(event.target.value)} />
      </div>
      <table className="w-full min-w-[700px] text-left text-sm">
        <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-3">Pseudonymous ID</th><th>Stress</th><th>Anxiety</th><th>Mood</th><th>Status</th><th /></tr></thead>
        <tbody>{visible.map((row) => <tr className="border-b border-slate-100" key={row.prediction_id}>
          <td className="py-4 font-mono text-xs">{row.student_id}</td><td><RiskBadge level={row.stress_risk} /></td>
          <td><RiskBadge level={row.anxiety_risk} /></td><td><RiskBadge level={row.depression_risk} /></td>
          <td>{row.reviewed ? "Reviewed" : "Needs review"}</td><td><button className="button-secondary" onClick={() => setSelected(row)}>Open record</button></td>
        </tr>)}</tbody>
      </table>
    </div>
    {selected && <CaseDrawer row={selected} close={() => setSelected(null)} />}
  </AppShell>;
}

function CaseDrawer({ row, close }) { const [detail, setDetail] = useState(null); const [note, setNote] = useState(""); useEffect(() => { api.get(`/counselor/students/${row.student_id}`).then((r) => setDetail(r.data)); }, [row]); async function saveNote() { await api.post(`/counselor/students/${row.student_id}/notes`, { note }); setNote(""); } return <div className="fixed inset-0 z-20 flex justify-end bg-ink/30"><aside className="h-full w-full max-w-lg overflow-y-auto bg-white p-6 shadow-2xl"><div className="flex justify-between"><div><p className="eyebrow">CASE REVIEW</p><h2 className="mt-1 text-xl font-bold">{row.student_id}</h2></div><button aria-label="Close drawer" className="text-2xl" onClick={close}>×</button></div><div className="mt-6 space-y-4"><div className="rounded-xl bg-sky p-4 text-sm">Human review is required before support action. This record is pseudonymized in the analytics view.</div>{detail?.predictions?.[0] && Object.entries(detail.predictions[0].top_factors || {}).map(([target, factors]) => <div key={target}><h3 className="mb-2 font-semibold capitalize">{target.replace("_risk", "")} factors</h3>{factors.map((factor) => <div className="mb-2 rounded-lg border border-slate-200 p-3 text-sm" key={`${target}-${factor.feature}`}><span className="font-medium">{factor.label}</span><span className="ml-2 text-slate-500">{factor.direction}</span></div>)}</div>)}<textarea className="input min-h-28" placeholder="Add a confidential case note" value={note} onChange={(e) => setNote(e.target.value)} /><button className="button-primary w-full" disabled={!note.trim()} onClick={saveNote}>Save case note</button></div></aside></div>; }
