import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function CounselorCharts({ distribution, trend, hasRows, highCount }) {
  return <>
    <div className="mb-6 grid gap-4 lg:grid-cols-3">
      <div className="card lg:col-span-2">
        <h2 className="mb-4 font-bold">{hasRows ? "Approved model indicator distribution" : "Individual model indicators unavailable"}</h2>
        <ResponsiveContainer width="100%" height={210}>
          <BarChart data={distribution}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="level" />
            <YAxis allowDecimals={false} />
            <Tooltip />
            <Bar dataKey="count" fill="#168f91" radius={[8, 8, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="card">
        <h2 className="font-bold">Human review guidance</h2>
        <p className="mt-3 text-4xl font-bold text-rose-600">{highCount ?? "—"}</p>
        <p className="mt-2 text-sm text-slate-600">Any approved model indicator requires qualified human review. No action is automatic.</p>
      </div>
    </div>
    <div className="card mb-6">
      <h2 className="mb-4 font-bold">{hasRows ? "Recent indicator trend" : "Indicator trend unavailable"}</h2>
      <ResponsiveContainer width="100%" height={190}>
        <LineChart data={trend}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <XAxis dataKey="name" hide />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Line type="monotone" dataKey="high" stroke="#ef6f6c" strokeWidth={3} dot={{ r: 4 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  </>;
}
