import { Link, NavLink, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";

export function Disclaimer() {
  return <footer className="mt-auto border-t border-slate-200 bg-white px-5 py-4 text-center text-xs text-slate-500">Mindful Campus is a confidential decision-support tool. Risk indicators are not clinical conclusions. Please speak with a qualified campus counselor for support.</footer>;
}

export function AppShell({ children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const links = user?.role === "student"
    ? [["/student/survey", "Check-in"], ["/student/summary", "My summary"], ["/student/focus", "Focus mode"], ["/student/planner", "Study planner"], ["/student/support", "Human support"]]
    : user?.role === "counselor"
      ? [["/counselor", "Counselor dashboard"]]
      : [["/admin", "Admin panel"]];
  return <div className="min-h-screen bg-mist text-ink">
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-4">
        <Link to="/" className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-2xl bg-teal text-xl text-white">✦</span><span><strong className="block text-lg">Mindful Campus</strong><small className="text-slate-500">Student wellbeing</small></span></Link>
        {user && <><button className="button-secondary" onClick={() => { logout(); navigate("/login"); }}>Sign out</button><nav aria-label="Main navigation" className="flex w-full flex-wrap gap-1 sm:w-auto sm:gap-2">{links.map(([to, label]) => <NavLink key={to} to={to} className={({ isActive }) => `rounded-lg px-3 py-2 text-sm focus-visible:outline focus-visible:outline-2 ${isActive ? "bg-sky font-semibold text-ink" : "text-slate-600 hover:bg-slate-50"}`}>{label}</NavLink>)}</nav></>}
      </div>
    </header>
    <main className="mx-auto flex min-h-[calc(100vh-153px)] max-w-7xl flex-col px-5 py-8">{children}</main>
    <Disclaimer />
  </div>;
}

export function ProtectedRoute({ children, roles }) {
  const { user } = useAuth();
  if (!user) return <NavigateTo to="/login" />;
  if (roles && !roles.includes(user.role)) return <NavigateTo to={user.role === "student" ? "/student/summary" : user.role === "counselor" ? "/counselor" : "/admin"} />;
  return children;
}

function NavigateTo({ to }) {
  return <Navigate to={to} replace />;
}

export function PageHeading({ eyebrow, title, description, action }) {
  return <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end"><div><p className="eyebrow">{eyebrow}</p><h1 className="mt-2 text-3xl font-bold tracking-tight">{title}</h1>{description && <p className="mt-2 max-w-2xl text-slate-600">{description}</p>}</div>{action}</div>;
}

export function RiskBadge({ level }) {
  const style = level === "High" ? "bg-rose-100 text-rose-700" : level === "Moderate" ? "bg-amber-100 text-amber-700" : "bg-emerald-100 text-emerald-700";
  return <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${style}`}>{level}</span>;
}

export function Loading() { return <div className="grid min-h-48 place-items-center text-slate-500">Loading your secure workspace…</div>; }

export function Alert({ children, tone = "amber" }) {
  return <div role="alert" className={`mb-5 rounded-xl border p-4 text-sm ${tone === "rose" ? "border-rose-200 bg-rose-50 text-rose-800" : "border-amber-200 bg-amber-50 text-amber-800"}`}>{children}</div>;
}
