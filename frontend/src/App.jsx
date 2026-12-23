import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./AuthContext";
import { ProtectedRoute } from "./components";

const page = (name) => lazy(() => import("./pages").then((pages) => ({ default: pages[name] })));
const Login = page("Login");
const Register = page("Register");
const Consent = page("Consent");
const StudentSummary = page("StudentSummary");
const Survey = page("Survey");
const CounselorDashboard = lazy(() => import("./CounselorDashboard"));
const AdminPanel = lazy(() => import("./AdminPanel"));
const GuardianDashboard = lazy(() => import("./GuardianDashboard").then((module) => ({ default: module.GuardianDashboard })));
const Planner = lazy(() => import("./Planner").then((module) => ({ default: module.Planner })));
const SupportResources = lazy(() => import("./SupportResources").then((module) => ({ default: module.SupportResources })));

function Home() {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "counselor") return <Navigate to="/counselor" replace />;
  if (user.role === "admin") return <Navigate to="/admin" replace />;
  return <Navigate to="/student/summary" replace />;
}

export function App() {
  return <AuthProvider><BrowserRouter><Suspense fallback={<div role="status" aria-live="polite" className="grid min-h-screen place-items-center bg-mist text-slate-600">Loading MINDFUL AI…</div>}><Routes>
    <Route path="/login" element={<Login />} />
    <Route path="/register" element={<Register />} />
    <Route path="/" element={<Home />} />
    <Route path="/consent" element={<ProtectedRoute roles={["student"]}><Consent /></ProtectedRoute>} />
    <Route path="/student/survey" element={<ProtectedRoute roles={["student"]}><Survey /></ProtectedRoute>} />
    <Route path="/student/summary" element={<ProtectedRoute roles={["student"]}><StudentSummary /></ProtectedRoute>} />
    <Route path="/student/focus" element={<ProtectedRoute roles={["student"]}><GuardianDashboard /></ProtectedRoute>} />
    <Route path="/student/planner" element={<ProtectedRoute roles={["student"]}><Planner /></ProtectedRoute>} />
    <Route path="/student/support" element={<ProtectedRoute roles={["student"]}><SupportResources /></ProtectedRoute>} />
    <Route path="/counselor" element={<ProtectedRoute roles={["counselor", "admin"]}><CounselorDashboard /></ProtectedRoute>} />
    <Route path="/admin" element={<ProtectedRoute roles={["admin"]}><AdminPanel /></ProtectedRoute>} />
    <Route path="/403" element={<div className="rounded-2xl bg-white p-8 text-center"><h1 className="text-2xl font-bold">Access restricted</h1><p className="mt-2 text-slate-600">This area is not available for the current role.</p></div>} />
    <Route path="*" element={<Navigate to="/" replace />} />
  </Routes></Suspense></BrowserRouter></AuthProvider>;
}
