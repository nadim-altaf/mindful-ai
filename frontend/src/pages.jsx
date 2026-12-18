import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAuth } from "./AuthContext";
import { api, friendlyError } from "./api";
import { AppShell, Disclaimer, Loading, PageHeading, RiskBadge } from "./components";
import { advanceSession, formatDuration, GUARDIAN_STORAGE_KEY, localDayKey, startSession, toggleSession } from "./guardian";

const ratingOptions = [0, 1, 2, 3];
const predictionLevels = new Set(["Low", "Moderate", "High"]);
function isValidNewPrediction(value) {
  return value && predictionLevels.has(value.stress_risk) &&
    predictionLevels.has(value.anxiety_risk) && predictionLevels.has(value.depression_risk) &&
    value.confidence && typeof value.confidence === "object" &&
    value.top_factors && typeof value.top_factors === "object";
}
const phqQuestions = ["Little interest or pleasure in doing things", "Feeling down, depressed, or hopeless", "Trouble sleeping or sleeping too much", "Feeling tired or having little energy", "Poor appetite or overeating", "Feeling bad about yourself", "Trouble concentrating", "Moving or speaking slowly or feeling restless", "Thoughts that you would be better off dead or hurting yourself"];
const gadQuestions = ["Feeling nervous, anxious, or on edge", "Not being able to stop or control worrying", "Worrying too much about different things", "Trouble relaxing", "Being so restless it is hard to sit still", "Becoming easily annoyed or irritable", "Feeling afraid as if something awful might happen"];
const ratingLabels = ["Not at all", "Several days", "Often", "Nearly daily"];

function RatingQuestionGroup({ question, index, name, selectedValue, onChange }) {
  return <fieldset className="min-w-0">
    <legend className="mb-3 text-sm font-medium">{index + 1}. {question}</legend>
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {ratingOptions.map((value) => <label
        key={value}
        className={`flex min-h-12 cursor-pointer items-center gap-2 rounded-xl border px-3 py-3 text-sm leading-5 transition focus-within:ring-2 focus-within:ring-teal focus-within:ring-offset-2 ${selectedValue === value ? "border-teal bg-sky font-semibold" : "border-slate-200 hover:border-teal"}`}
      >
        <input
          type="radio"
          name={name}
          value={value}
          checked={selectedValue === value}
          onChange={() => onChange(value)}
          className="h-4 w-4 shrink-0 accent-teal"
        />
        <span>{ratingLabels[value]}</span>
      </label>)}
    </div>
  </fieldset>;
}

export function Login() {
  const { login } = useAuth(); const navigate = useNavigate(); const [form, setForm] = useState({ email: "", password: "" }); const [error, setError] = useState("");
  async function submit(e) { e.preventDefault(); try { await login(form.email, form.password); navigate("/"); } catch (err) { setError(friendlyError(err)); } }
  return <AuthPage title="Welcome back" subtitle="A calm space to check in and connect with support."><form onSubmit={submit} className="space-y-4"><Field label="Email" type="email" value={form.email} onChange={(v) => setForm({ ...form, email: v })} /><Field label="Password" type="password" value={form.password} onChange={(v) => setForm({ ...form, password: v })} />{error && <Alert>{error}</Alert>}<button className="button-primary w-full">Sign in securely</button><p className="text-center text-sm text-slate-600">New here? <Link className="font-semibold text-teal" to="/register">Create a student account</Link></p></form></AuthPage>;
}

export function Register() {
  const { register } = useAuth(); const navigate = useNavigate(); const [form, setForm] = useState({ full_name: "", email: "", password: "" }); const [error, setError] = useState("");
  async function submit(e) { e.preventDefault(); try { await register(form); navigate("/consent"); } catch (err) { setError(friendlyError(err)); } }
  return <AuthPage title="Create your account" subtitle="Your information stays private and under your control."><form onSubmit={submit} className="space-y-4"><Field label="Full name" value={form.full_name} onChange={(v) => setForm({ ...form, full_name: v })} /><Field label="Email" type="email" value={form.email} onChange={(v) => setForm({ ...form, email: v })} /><Field label="Password" type="password" hint="At least 8 characters" value={form.password} onChange={(v) => setForm({ ...form, password: v })} />{error && <Alert>{error}</Alert>}<button className="button-primary w-full">Create account</button><p className="text-center text-sm text-slate-600">Already registered? <Link className="font-semibold text-teal" to="/login">Sign in</Link></p></form></AuthPage>;
}

function AuthPage({ title, subtitle, children }) { return <div className="flex min-h-screen flex-col bg-mist"><div className="grid flex-1 place-items-center p-5"><div className="grid w-full max-w-5xl overflow-hidden rounded-3xl bg-white shadow-soft lg:grid-cols-2"><div className="hidden bg-gradient-to-br from-ink to-teal p-12 text-white lg:block"><p className="eyebrow text-sky">MINDFUL CAMPUS</p><h1 className="mt-10 text-4xl font-bold">Small check-ins can open the door to meaningful support.</h1><p className="mt-5 leading-7 text-sky">A private decision-support space for students, counselors and care teams.</p></div><div className="p-8 sm:p-12"><p className="eyebrow">SECURE ACCESS</p><h2 className="mt-2 text-3xl font-bold">{title}</h2><p className="mt-2 mb-8 text-slate-600">{subtitle}</p>{children}</div></div></div><Disclaimer /></div>; }

export function Consent() {
  const navigate = useNavigate(); const [error, setError] = useState(""); const [saving, setSaving] = useState(false); const [loading, setLoading] = useState(true); const [loaded, setLoaded] = useState(false);
  const [choices, setChoices] = useState({ wellbeing_assessments: false, device_usage: false, journal_lifestyle: false, cloud_companion: false });
  const purposes = [
    ["wellbeing_assessments", "Wellbeing assessments", "Share PHQ-9, GAD-7, and related self-reported assessment responses with the backend for your personal summary and consented human review."],
    ["device_usage", "Device usage data", "Share daily totals, categories, and app-level usage minutes for digital wellness insights. Android Usage Access is separately optional."],
    ["journal_lifestyle", "Mood journal and lifestyle", "Store journal entries, lifestyle check-ins, and personal focus or planning records in your account."],
    ["cloud_companion", "Cloud AI Companion", "Send messages you submit to the backend for a supportive response. This endpoint does not save chat history."]
  ];
  async function loadChoices() {
    setLoading(true); setError("");
    try {
      const { data } = await api.get("/consent");
      setChoices(Object.fromEntries(purposes.map(([key]) => [key, data.purposes?.[key]?.granted === true])));
      setLoaded(true);
    } catch (err) { setError(`Current privacy choices could not be loaded. Retry before editing to avoid changing unrelated purposes. ${friendlyError(err)}`); }
    finally { setLoading(false); }
  }
  useEffect(() => { loadChoices(); }, []);
  async function save(next) {
    if (!loaded) return;
    setSaving(true); setError("");
    try {
      await api.put("/consent", { purposes: next });
      setChoices(next);
      navigate(next.wellbeing_assessments ? "/student/survey" : "/");
    } catch (err) { setError(friendlyError(err)); }
    finally { setSaving(false); }
  }
  return <AppShell><div className="mx-auto w-full max-w-2xl"><PageHeading eyebrow="YOUR CONTROL" title="Choose how your data is used" description="Each optional purpose is separate. Review and change these choices whenever you need." /><div className="card space-y-5"><div className="rounded-2xl bg-sky p-5"><h2 className="font-semibold">Your choice is voluntary</h2><p className="mt-2 text-sm leading-6 text-slate-700">Declining any or all purposes does not block basic account access or local-only features. Risk indicators are non-diagnostic decision support, not medical diagnoses. No action is taken automatically from a prediction.</p></div><div className="space-y-3">{purposes.map(([key, title, description]) => <label key={key} className="flex gap-3 rounded-xl border border-slate-200 p-4 text-sm"><input type="checkbox" checked={choices[key]} disabled={!loaded || loading || saving} onChange={(e) => setChoices((old) => ({ ...old, [key]: e.target.checked }))} className="mt-1 accent-teal" /><span><strong>{title}</strong><span className="mt-1 block leading-6 text-slate-600">{description}</span></span></label>)}</div><ul className="space-y-2 text-xs text-slate-600"><li>✓ Records are limited by role-based permissions.</li><li>✓ Analytics use a pseudonymous student identifier.</li><li>✓ You can withdraw each purpose whenever you choose.</li></ul>{loading && <p role="status" className="text-sm text-slate-600">Loading saved privacy choices…</p>}{error && <Alert>{error}</Alert>}{!loaded && !loading && <button onClick={loadChoices} className="button-secondary">Retry loading choices</button>}<div className="grid gap-3 sm:grid-cols-3"><button disabled={!loaded || saving} onClick={() => save(Object.fromEntries(purposes.map(([key]) => [key, true])))} className="button-secondary">Accept all</button><button disabled={!loaded || saving} onClick={() => save(Object.fromEntries(purposes.map(([key]) => [key, false])))} className="button-secondary">Decline all</button><button disabled={!loaded || saving} onClick={() => save(choices)} className="button-primary">{saving ? "Saving…" : "Save choices"}</button></div></div></div></AppShell>;
}

export function Survey() {
  const [step, setStep] = useState(0); const [phq, setPhq] = useState(Array(9).fill(0)); const [gad, setGad] = useState(Array(7).fill(0)); const [life, setLife] = useState({ sleep_hours: 7, social_activity_per_week: 3, attendance_percentage: 85, gpa_trend: "stable", stress_level: 3, year_of_study: 1 }); const [error, setError] = useState(""); const [saving, setSaving] = useState(false); const navigate = useNavigate();
  const [lifestyleConsentAtEntry, setLifestyleConsentAtEntry] = useState(null);
  useEffect(() => {
    let active = true;
    api.get("/consent")
      .then(({ data }) => { if (active) setLifestyleConsentAtEntry(data.purposes?.journal_lifestyle?.granted === true); })
      .catch(() => { if (active) setLifestyleConsentAtEntry(false); });
    return () => { active = false; };
  }, []);
  const phqTotal = phq.reduce((a, b) => a + b, 0); const gadTotal = gad.reduce((a, b) => a + b, 0); const safety = phq[8] > 0 || phqTotal >= 20; const questions = step === 0 ? phqQuestions : step === 1 ? gadQuestions : [];
  async function submit() {
    setSaving(true);
    setError("");
    let assessmentSaved = false;
    let surveyId;
    let lifestyleId;
    const submission = { saved: false, phq9Total: phqTotal, gad7Total: gadTotal, status: "assessment_only", prediction: null };
    try {
      const initialConsent = (await api.get("/consent")).data;
      if (initialConsent.purposes?.wellbeing_assessments?.granted !== true) {
        setError("Assessment consent is not active. Your answers were not sent. Review your privacy choices if you want to submit them.");
        return;
      }

      const { data: surveyRecord } = await api.post("/surveys", {
        phq9_total: phqTotal,
        gad7_total: gadTotal,
        phq9_item_9: phq[8],
      });
      assessmentSaved = true;
      submission.saved = true;
      if (!Number.isInteger(surveyRecord?.id) || surveyRecord.id < 1) {
        submission.status = "submission_id_unavailable";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }
      surveyId = surveyRecord.id;

      let currentConsent;
      try {
        currentConsent = (await api.get("/consent")).data;
      } catch {
        submission.status = "consent_unavailable";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }

      const purposes = currentConsent.purposes || {};
      if (purposes.wellbeing_assessments?.granted !== true) {
        submission.status = "assessment_withdrawn_before_lifestyle";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }
      if (purposes.journal_lifestyle?.granted !== true) {
        submission.status = initialConsent.purposes?.journal_lifestyle?.granted === true
          ? "lifestyle_withdrawn"
          : "lifestyle_not_granted";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }
      if (lifestyleConsentAtEntry !== true) {
        submission.status = "lifestyle_not_collected";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }

      try {
        const { data: lifestyleRecord } = await api.post("/lifestyle", life);
        if (!Number.isInteger(lifestyleRecord?.id) || lifestyleRecord.id < 1) {
          submission.status = "lifestyle_id_unavailable";
          navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
          return;
        }
        lifestyleId = lifestyleRecord.id;
      } catch (err) {
        submission.status = err.response?.status === 403 ? "lifestyle_withdrawn" : "lifestyle_unconfirmed";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }

      // Recheck both purposes immediately before the prediction request; the API enforces them again.
      try {
        currentConsent = (await api.get("/consent")).data;
      } catch {
        submission.status = "prediction_consent_unavailable";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }
      const latestPurposes = currentConsent.purposes || {};
      if (latestPurposes.wellbeing_assessments?.granted !== true || latestPurposes.journal_lifestyle?.granted !== true) {
        submission.status = latestPurposes.wellbeing_assessments?.granted !== true
          ? "assessment_withdrawn"
          : "prediction_consent_withdrawn";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
        return;
      }

      try {
        const { data: prediction } = await api.post("/predictions/run", {
          survey_id: surveyId,
          lifestyle_id: lifestyleId,
        });
        if (isValidNewPrediction(prediction)) {
          submission.status = "prediction_generated";
          submission.prediction = prediction;
        } else {
          submission.status = "prediction_unavailable";
        }
      } catch (err) {
        submission.status = err.response?.status === 403
          ? "prediction_consent_withdrawn"
          : "prediction_unavailable";
      }
      navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
    } catch (err) {
      if (assessmentSaved) {
        submission.status = "consent_unavailable";
        navigate("/student/summary", { replace: true, state: { assessmentSubmission: submission } });
      } else {
        setError(friendlyError(err));
      }
    } finally {
      setSaving(false);
    }
  }
  return <AppShell><div className="mx-auto w-full max-w-3xl"><PageHeading eyebrow={`STEP ${step + 1} OF 3`} title="Your wellbeing check-in" description="Answer based on how you have felt over the last two weeks. There are no right or wrong answers." /><div className="mb-8 h-2 overflow-hidden rounded-full bg-slate-200"><div className="h-full rounded-full bg-teal transition-all" style={{ width: `${((step + 1) / 3) * 100}%` }} /></div>{safety && <Alert tone="rose">You deserve support right now. Please contact your campus counselor or the helpline: {import.meta.env.VITE_HELPLINE || "your local emergency service"}. You do not have to handle difficult feelings alone.</Alert>}{step < 2 ? <div className="card"><h2 className="mb-6 text-xl font-bold">{step === 0 ? "PHQ-9 mood check" : "GAD-7 worry check"}</h2><div className="space-y-5">{questions.map((question, i) => <RatingQuestionGroup key={question} question={question} index={i} name={`assessment-${step}-${i}`} selectedValue={(step === 0 ? phq : gad)[i]} onChange={(value) => (step === 0 ? setPhq : setGad)((old) => old.map((item, index) => index === i ? value : item))} />)}</div><button className="button-primary mt-8 w-full" onClick={() => setStep(step + 1)}>Continue</button></div> : lifestyleConsentAtEntry === null ? <p className="card" role="status">Checking your saved privacy choice before showing optional routine questions…</p> : lifestyleConsentAtEntry ? <LifestyleForm life={life} setLife={setLife} onSubmit={submit} saving={saving} /> : <div className="card"><h2 className="text-xl font-bold">Assessment-only check-in</h2><p className="mt-2 text-sm leading-6 text-slate-600">Lifestyle questions are hidden because separate lifestyle consent is not active or could not be verified. You can submit your assessment without sharing routine details.</p><button className="button-primary mt-8 w-full" disabled={saving} onClick={submit}>{saving ? "Saving your assessment…" : "Save assessment"}</button></div>}{error && <Alert>{error}</Alert>}</div></AppShell>;
}

function LifestyleForm({ life, setLife, onSubmit, saving }) { const set = (key, value) => setLife({ ...life, [key]: value }); return <div className="card"><h2 className="text-xl font-bold">A little about your routine</h2><p className="mb-6 mt-2 text-sm text-slate-600">These optional self-reported details support reflection on routines. They are not diagnostic indicators.</p><div className="grid gap-5 sm:grid-cols-2"><Field label="Average sleep hours" type="number" min="0" max="24" value={life.sleep_hours} onChange={(v) => set("sleep_hours", Number(v))} /><Field label="Social activities per week" type="number" min="0" value={life.social_activity_per_week} onChange={(v) => set("social_activity_per_week", Number(v))} /><Field label="Attendance percentage" type="number" min="0" max="100" value={life.attendance_percentage} onChange={(v) => set("attendance_percentage", Number(v))} /><Select label="GPA trend" value={life.gpa_trend} onChange={(v) => set("gpa_trend", v)} options={["improving", "stable", "declining"]} /><Field label="Current stress level (1–5)" type="number" min="1" max="5" value={life.stress_level} onChange={(v) => set("stress_level", Number(v))} /><Field label="Year of study" type="number" min="1" max="10" value={life.year_of_study} onChange={(v) => set("year_of_study", Number(v))} /></div><button disabled={saving} className="button-primary mt-8 w-full" onClick={onSubmit}>{saving ? "Saving your check-in…" : "Complete check-in"}</button></div>; }

export function StudentSummary() {
  const location = useLocation();
  const assessmentSubmission = location.state?.assessmentSubmission;
  const isSubmissionResult = assessmentSubmission?.saved === true;
  const [data, setData] = useState(null);
  const [intelligence, setIntelligence] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (isSubmissionResult) return;
    Promise.all([api.get("/me/summary"), api.get("/me/intelligence")]).then(([summary, insight]) => {
      setData(summary.data); setIntelligence(insight.data);
    }).catch((e) => setError(friendlyError(e)));
  }, [isSubmissionResult]);
  if (isSubmissionResult) return <AssessmentSubmissionResult submission={assessmentSubmission} />;
  if (error) return <AppShell><Alert>{error}</Alert></AppShell>;
  if (!data) return <AppShell><Loading /></AppShell>;
  const p = data.latest_prediction;
  const changes = data.changes;
  return <AppShell>
    <PageHeading eyebrow="YOUR PRIVATE SUMMARY" title="A moment to reflect" description="Your check-in responses are self-reported screening information. Questionnaire scores are not ML predictions or diagnoses." action={<Link className="button-primary" to="/student/survey">New check-in</Link>} />
    {!p ? <div className="card"><h2 className="text-xl font-bold">{data.latest_self_reported_screening ? "Your self-reported screening scores" : "Your first check-in is waiting"}</h2>{data.latest_self_reported_screening ? <><p className="my-3 text-sm leading-6 text-slate-600">These questionnaire totals summarize your own responses. They are not an ML-generated prediction, diagnosis, or clinical conclusion.</p><div className="grid gap-3 sm:grid-cols-2"><div className="rounded-xl bg-mist p-4"><p className="text-sm text-slate-500">PHQ-9 self-reported total</p><p className="mt-1 text-2xl font-bold">{data.latest_self_reported_screening.phq9_total}</p></div><div className="rounded-xl bg-mist p-4"><p className="text-sm text-slate-500">GAD-7 self-reported total</p><p className="mt-1 text-2xl font-bold">{data.latest_self_reported_screening.gad7_total}</p></div></div></> : <><p className="my-3 text-slate-600">Complete an optional check-in to review your self-reported questionnaire responses.</p><Link to="/student/survey" className="button-primary inline-block">Start check-in</Link></>}<p className="mt-4 text-sm leading-6 text-slate-600">Individualized model indicators are unavailable while the current model artifacts lack verified provenance and governance approval.</p></div> : <>
      <div className="mb-4 rounded-xl bg-sky p-4 text-sm leading-6">These model-generated indicators are available only for a model with verified provenance and governance approval. They are non-diagnostic and do not trigger actions automatically.</div><div className="grid gap-4 md:grid-cols-3"><SummaryCard title="Stress indicator" level={p.stress_risk} /><SummaryCard title="Anxiety indicator" level={p.anxiety_risk} /><SummaryCard title="Mood wellbeing indicator" level={p.depression_risk} /></div>
      <div className="card mt-6">
        <h2 className="font-bold">What changed since your last check-in?</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">{changes.message}</p>
        {changes.available && <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {changes.reported_inputs.map((item) => <div key={item.name} className="rounded-xl bg-mist p-3 text-sm"><p className="font-semibold">{item.name}</p><p className="mt-1 text-slate-600">{item.direction} by {Math.abs(item.delta)} (current: {item.current})</p></div>)}
        </div>}
        {changes.risk_indicators.length > 0 && <p className="mt-4 text-xs text-slate-500">Risk indicators are model outputs, not clinical conclusions. Reported score changes do not prove a change in underlying wellbeing.</p>}
      </div>
      {intelligence?.available && <div className="card mt-6">
        <h2 className="font-bold">Observed wellbeing patterns</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">These explanations use only your consented records. They describe observed patterns and do not establish causes or clinical conclusions.</p>
        {intelligence.patterns.length > 0 ? <div className="mt-4 space-y-3">{intelligence.patterns.map((pattern) => <div className="rounded-xl bg-mist p-3" key={pattern.title}><p className="font-semibold">{pattern.title}</p><p className="mt-1 text-sm text-slate-600">{pattern.detail}</p><p className="mt-1 text-xs text-slate-500">{pattern.caveat}</p></div>)}</div> : <p className="mt-4 text-sm text-slate-600">No concerning combination was identified in the available records.</p>}
        {intelligence.suggestions.length > 0 && <div className="mt-5"><h3 className="text-sm font-semibold">Personalized, reversible suggestions</h3><ul className="mt-2 space-y-2 text-sm text-slate-600">{intelligence.suggestions.slice(0, 4).map((suggestion) => <li key={`${suggestion.type}-${suggestion.title}`}><strong>{suggestion.title}:</strong> {suggestion.message}</li>)}</ul></div>}
        <p className="mt-4 text-xs text-slate-500">{intelligence.limitations[0]}</p>
      </div>}
      <div className="card mt-6">
        <h2 className="font-bold">Model factor associations</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">These are associations learned from the trained model for this check-in, not causes or clinical conclusions.</p>
        <div className="mt-4 grid gap-3 md:grid-cols-3">{Object.entries(p.top_factors || {}).map(([target, factors]) => <div key={target}><h3 className="text-sm font-semibold">{target.replace("_", " ")}</h3><ul className="mt-2 space-y-2 text-xs text-slate-600">{factors.slice(0, 3).map((factor) => <li key={`${target}-${factor.feature}`}>{factor.label}: {factor.direction}</li>)}</ul></div>)}</div>
      </div>
      <div className="card mt-6"><h2 className="font-bold">Supportive next steps</h2><p className="mt-2 text-sm leading-6 text-slate-600">Consider speaking with someone you trust, maintaining a regular sleep routine, and connecting with your campus counseling service. A human counselor should always review concerns before any action is taken.</p></div>
    </>}
  </AppShell>;
}
function SummaryCard({ title, level }) { return <div className="card"><p className="text-sm text-slate-500">{title}</p><div className="mt-4 flex items-center justify-between"><span className="text-2xl font-bold">{level}</span><RiskBadge level={level} /></div></div>; }

function AssessmentSubmissionResult({ submission }) {
  const statusText = {
    lifestyle_not_granted: "Your assessment was saved. Lifestyle details were not sent, and no new prediction was requested because separate lifestyle permission was not granted.",
    lifestyle_not_collected: "Your assessment was saved. Routine details were not collected or sent in this check-in, so no prediction was requested.",
    submission_id_unavailable: "Your assessment was saved, but its submission ID could not be confirmed. Lifestyle details and prediction were not sent.",
    lifestyle_withdrawn: "Your assessment was saved. Lifestyle permission was no longer active, so those details were not submitted and no new prediction was requested.",
    lifestyle_unconfirmed: "Your assessment was saved. We could not confirm whether the separate lifestyle submission completed, so no prediction was requested.",
    lifestyle_id_unavailable: "Your assessment and lifestyle details were submitted, but the lifestyle record ID could not be confirmed. No prediction was requested.",
    assessment_withdrawn_before_lifestyle: "Your assessment was saved while permission was active, but assessment permission is now off. Its scores are hidden; lifestyle details were not submitted and no prediction was requested.",
    assessment_withdrawn: "Your assessment was saved while permission was active, but assessment permission is now off. Its scores and any prediction are not shown here.",
    consent_unavailable: "Your assessment was saved. Current permission could not be confirmed, so no lifestyle information or prediction was sent.",
    prediction_consent_unavailable: "Your assessment and lifestyle details were saved. Current permissions could not be confirmed again, so no prediction was requested.",
    prediction_consent_withdrawn: "Your assessment and lifestyle details were saved. Required permission is no longer active, so no new prediction was requested.",
    prediction_unavailable: "Your assessment and lifestyle details were saved. A new prediction was not returned for this submission.",
    prediction_generated: "Your assessment and lifestyle details were saved. A new model-generated result was returned for this submission.",
  }[submission.status] || "Your assessment was saved. No new prediction was generated for this submission.";
  const showScores = !["assessment_withdrawn", "assessment_withdrawn_before_lifestyle"].includes(submission.status);
  const prediction = submission.status === "prediction_generated" && isValidNewPrediction(submission.prediction)
    ? submission.prediction
    : null;

  return <AppShell><div className="mx-auto w-full max-w-3xl">
    <PageHeading eyebrow="CHECK-IN COMPLETE" title="Your assessment was saved" description="Questionnaire totals are self-reported screening information. They are separate from any model-generated result and are not diagnoses." />
    <div className="card" role="status">
      <p className="leading-6 text-slate-700">{statusText}</p>
      {showScores && <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl bg-mist p-4"><p className="text-sm text-slate-500">PHQ-9 self-reported total</p><p className="mt-1 text-2xl font-bold">{submission.phq9Total}</p></div>
        <div className="rounded-xl bg-mist p-4"><p className="text-sm text-slate-500">GAD-7 self-reported total</p><p className="mt-1 text-2xl font-bold">{submission.gad7Total}</p></div>
      </div>}
    </div>
    {prediction && <section className="mt-6" aria-labelledby="new-prediction-heading">
      <h2 id="new-prediction-heading" className="mb-3 text-xl font-bold">New model-generated indicators for this check-in</h2>
      <p className="mb-4 text-sm leading-6 text-slate-600">These are non-diagnostic decision-support outputs returned by the authorized prediction service. They are not the questionnaire scores.</p>
      <div className="grid gap-4 md:grid-cols-3"><SummaryCard title="Stress indicator" level={prediction.stress_risk} /><SummaryCard title="Anxiety indicator" level={prediction.anxiety_risk} /><SummaryCard title="Mood wellbeing indicator" level={prediction.depression_risk} /></div>
    </section>}
    <p className="mt-6 text-sm text-slate-600">You can continue at your own pace. No additional permission is required to leave this page.</p>
  </div></AppShell>;
}

export function FocusMode() {
  const [state, setState] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(GUARDIAN_STORAGE_KEY) || "null");
      return saved || { session: null, focusMinutesToday: 0, focusDay: localDayKey(), socialLimit: 120, focusGoal: 60 };
    } catch {
      return { session: null, focusMinutesToday: 0, focusDay: localDayKey(), socialLimit: 120, focusGoal: 60 };
    }
  });
  const [customMinutes, setCustomMinutes] = useState(30);
  const current = state.session ? advanceSession(state.session) : null;
  useEffect(() => {
    const timer = setInterval(() => setState((old) => {
      const day = localDayKey();
      if (old.focusDay !== day) return { ...old, focusDay: day, focusMinutesToday: 0, session: null };
      return { ...old, session: old.session ? advanceSession(old.session) : null };
    }), 1000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    localStorage.setItem(GUARDIAN_STORAGE_KEY, JSON.stringify(state));
  }, [state]);
  function chooseSession(minutes) {
    setState((old) => ({ ...old, session: startSession(minutes) }));
  }
  function updateSession() {
    setState((old) => ({ ...old, session: old.session ? toggleSession(old.session) : null }));
  }
  function finishSession() {
    setState((old) => {
      const session = old.session ? advanceSession(old.session) : null;
      if (!session) return old;
      const completedMinutes = session.status === "finished" ? Math.round(session.durationSeconds / 60) : Math.round((session.durationSeconds - session.remainingSeconds) / 60);
      return { ...old, session: null, focusMinutesToday: old.focusMinutesToday + completedMinutes };
    });
  }
  function setLimit(event) {
    const value = Number(event.target.value);
    if (Number.isFinite(value) && value >= 1 && value <= 1440) setState((old) => ({ ...old, socialLimit: value }));
  }
  return <AppShell><PageHeading eyebrow="DIGITAL WELLBEING" title="Focus mode" description="A private timer and goal space. It does not block apps, notifications, or calls." />
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="card" aria-labelledby="focus-session-heading">
        <h2 id="focus-session-heading" className="text-xl font-bold">Focus session</h2>
        <p className="mt-2 text-sm text-slate-600">Choose a gentle focus period. Leaving this page does not reset the timer.</p>
        {current ? <div className="mt-6 text-center"><p className="text-6xl font-bold tracking-tight text-teal">{formatDuration(current.remainingSeconds)}</p><p className="mt-2 text-sm capitalize text-slate-500">{current.status}</p><div className="mt-6 flex justify-center gap-3">{current.status !== "finished" && <button className="button-primary" onClick={updateSession}>{current.status === "running" ? "Pause" : "Resume"}</button>}<button className="button-secondary" onClick={finishSession}>Finish</button></div></div> : <div className="mt-6 grid grid-cols-3 gap-3">{[25, 45, 60].map((minutes) => <button key={minutes} className="button-secondary" onClick={() => chooseSession(minutes)}>{minutes} min</button>)}</div>}
        {!current && <div className="mt-4 flex gap-2"><input className="input" type="number" min="1" max="240" value={customMinutes} onChange={(event) => setCustomMinutes(Number(event.target.value))} aria-label="Custom focus minutes" /><button className="button-primary" onClick={() => chooseSession(customMinutes)}>Custom</button></div>}
        <p className="mt-5 text-xs text-slate-500">Focus mode is a reminder and timer. It is not Android app blocking.</p>
      </section>
      <section className="card" aria-labelledby="goals-heading">
        <h2 id="goals-heading" className="text-xl font-bold">Today’s wellbeing goals</h2>
        <label className="mt-5 block text-sm font-semibold">Daily focus goal (minutes)<input className="input mt-2" type="number" min="1" max="1440" value={state.focusGoal} onChange={(event) => setState((old) => ({ ...old, focusGoal: Number(event.target.value) }))} /></label>
        <p className="mt-4 text-sm text-slate-600">Focus completed today: <strong>{state.focusMinutesToday} minutes</strong></p>
        <label className="mt-5 block text-sm font-semibold">Optional social-media reminder limit (minutes)<input className="input mt-2" type="number" min="1" max="1440" value={state.socialLimit} onChange={setLimit} /></label>
        <p className="mt-4 text-sm text-slate-600">Actual social-media usage: unavailable in this web app. Remaining time will only be shown by a future Android client after the user grants Usage Access.</p>
        <p className="mt-5 text-xs text-slate-500">Android usage statistics require a future native mobile client and explicit system permission. No usage data is uploaded or invented here.</p>
      </section>
    </div>
  </AppShell>;
}

export function CounselorDashboard() { const [rows, setRows] = useState([]); const [risk, setRisk] = useState(""); const [selected, setSelected] = useState(null); const [filter, setFilter] = useState(""); const load = () => api.get("/counselor/students", { params: risk ? { risk } : {} }).then((r) => setRows(r.data)); useEffect(load, [risk]); const distribution = rows.length ? ["Low", "Moderate", "High"].map((level) => ({ level, count: rows.filter((r) => [r.stress_risk, r.anxiety_risk, r.depression_risk].includes(level)).length })) : []; const trend = rows.length ? rows.slice(0, 8).map((r, i) => ({ name: `Check-in ${i + 1}`, high: [r.stress_risk, r.anxiety_risk, r.depression_risk].filter((x) => x === "High").length })) : []; const visible = rows.filter((r) => r.student_id.toLowerCase().includes(filter.toLowerCase())); return <AppShell><PageHeading eyebrow="COUNSELOR SPACE" title="Student support overview" description="Review consented records thoughtfully. No outreach is triggered automatically." action={<select className="input w-auto" value={risk} onChange={(e) => setRisk(e.target.value)}><option value="">All approved indicators</option><option>High</option><option>Moderate</option><option>Low</option></select>} />{rows.length === 0 && <div role="status" className="card mb-6"><h2 className="font-semibold">No approved individual indicators are available</h2><p className="mt-2 text-sm leading-6 text-slate-600">The current model artifacts lack verified provenance and governance approval. The dashboard does not show risk counts or student risk claims while this remains unresolved.</p></div>}<div className="mb-6 grid gap-4 lg:grid-cols-3"><div className="card lg:col-span-2"><h2 className="mb-4 font-bold">{rows.length ? "Approved model indicator distribution" : "Individual model indicators unavailable"}</h2><ResponsiveContainer width="100%" height={210}><BarChart data={distribution}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="level" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="#168f91" radius={[8, 8, 0, 0]} /></BarChart></ResponsiveContainer></div><div className="card"><h2 className="font-bold">Human review guidance</h2><p className="mt-3 text-4xl font-bold text-rose-600">{rows.length ? rows.filter((r) => [r.stress_risk, r.anxiety_risk, r.depression_risk].includes("High")).length : "—"}</p><p className="mt-2 text-sm text-slate-600">Any approved model indicator requires qualified human review. No action is automatic.</p></div></div><div className="card mb-6"><h2 className="mb-4 font-bold">{rows.length ? "Recent indicator trend" : "Indicator trend unavailable"}</h2><ResponsiveContainer width="100%" height={190}><LineChart data={trend}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" hide /><YAxis allowDecimals={false} /><Tooltip /><Line type="monotone" dataKey="high" stroke="#ef6f6c" strokeWidth={3} dot={{ r: 4 }} /></LineChart></ResponsiveContainer></div><div className="card overflow-x-auto"><div className="mb-4 flex flex-wrap justify-between gap-3"><h2 className="font-bold">Students with approved model indicators</h2><input className="input max-w-xs" placeholder="Filter pseudonymous ID" value={filter} onChange={(e) => setFilter(e.target.value)} /></div><table className="w-full min-w-[700px] text-left text-sm"><thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-3">Pseudonymous ID</th><th>Stress</th><th>Anxiety</th><th>Mood</th><th>Status</th><th /></tr></thead><tbody>{visible.map((row) => <tr className="border-b border-slate-100" key={row.prediction_id}><td className="py-4 font-mono text-xs">{row.student_id}</td><td><RiskBadge level={row.stress_risk} /></td><td><RiskBadge level={row.anxiety_risk} /></td><td><RiskBadge level={row.depression_risk} /></td><td>{row.reviewed ? "Reviewed" : "Needs review"}</td><td><button className="button-secondary" onClick={() => setSelected(row)}>Open record</button></td></tr>)}</tbody></table></div>{selected && <CaseDrawer row={selected} close={() => setSelected(null)} />}</AppShell>; }

function CaseDrawer({ row, close }) { const [detail, setDetail] = useState(null); const [note, setNote] = useState(""); useEffect(() => { api.get(`/counselor/students/${row.student_id}`).then((r) => setDetail(r.data)); }, [row]); async function saveNote() { await api.post(`/counselor/students/${row.student_id}/notes`, { note }); setNote(""); } return <div className="fixed inset-0 z-20 flex justify-end bg-ink/30"><aside className="h-full w-full max-w-lg overflow-y-auto bg-white p-6 shadow-2xl"><div className="flex justify-between"><div><p className="eyebrow">CASE REVIEW</p><h2 className="mt-1 text-xl font-bold">{row.student_id}</h2></div><button aria-label="Close drawer" className="text-2xl" onClick={close}>×</button></div><div className="mt-6 space-y-4"><div className="rounded-xl bg-sky p-4 text-sm">Human review is required before support action. This record is pseudonymized in the analytics view.</div>{detail?.predictions?.[0] && Object.entries(detail.predictions[0].top_factors || {}).map(([target, factors]) => <div key={target}><h3 className="mb-2 font-semibold capitalize">{target.replace("_risk", "")} factors</h3>{factors.map((factor) => <div className="mb-2 rounded-lg border border-slate-200 p-3 text-sm" key={`${target}-${factor.feature}`}><span className="font-medium">{factor.label}</span><span className="ml-2 text-slate-500">{factor.direction}</span></div>)}</div>)}<textarea className="input min-h-28" placeholder="Add a confidential case note" value={note} onChange={(e) => setNote(e.target.value)} /><button className="button-primary w-full" disabled={!note.trim()} onClick={saveNote}>Save case note</button></div></aside></div>; }

export function AdminPanel() { const [users, setUsers] = useState([]); const [audit, setAudit] = useState([]); const [stats, setStats] = useState(null); useEffect(() => { Promise.all([api.get("/admin/users"), api.get("/admin/audit"), api.get("/admin/stats")]).then(([u, a, s]) => { setUsers(u.data); setAudit(a.data); setStats(s.data); }); }, []); return <AppShell><PageHeading eyebrow="ADMINISTRATION" title="System oversight" description="Manage access and monitor aggregate, privacy-preserving activity." /><div className="grid gap-4 md:grid-cols-3"><div className="card"><p className="text-sm text-slate-500">Total accounts</p><p className="mt-2 text-3xl font-bold">{users.length}</p></div><div className="card"><p className="text-sm text-slate-500">Active consent records</p><p className="mt-2 text-3xl font-bold">{stats?.students_with_consent ?? "—"}</p></div><div className="card"><p className="text-sm text-slate-500">Audit events</p><p className="mt-2 text-3xl font-bold">{audit.length}</p></div></div><div className="mt-6 grid gap-6 lg:grid-cols-2"><div className="card overflow-x-auto"><h2 className="mb-4 font-bold">Users and roles</h2><table className="w-full min-w-[500px] text-left text-sm"><thead><tr className="border-b text-slate-500"><th className="py-3">Name</th><th>Email</th><th>Role</th><th>Status</th></tr></thead><tbody>{users.map((u) => <tr key={u.id} className="border-b border-slate-100"><td className="py-3">{u.full_name}</td><td>{u.email}</td><td><span className="rounded-full bg-sky px-2 py-1 text-xs">{u.role}</span></td><td>{u.is_active ? "Active" : "Paused"}</td></tr>)}</tbody></table></div><div className="card overflow-x-auto"><h2 className="mb-4 font-bold">Audit log</h2><div className="space-y-3 text-sm">{audit.slice(0, 10).map((entry) => <div key={entry.id} className="border-b border-slate-100 pb-3"><p className="font-medium">{entry.action}</p><p className="text-xs text-slate-500">Actor {entry.actor_id ?? "system"} · Target {entry.target_user_id ?? "—"} · {new Date(entry.created_at).toLocaleString()}</p></div>)}</div></div></div></AppShell>; }

function Field({ label, type = "text", value, onChange, hint, ...props }) { return <label className="block text-sm font-medium">{label}<input className="input mt-2" type={type} value={value} onChange={(e) => onChange(e.target.value)} {...props} />{hint && <span className="mt-1 block text-xs font-normal text-slate-500">{hint}</span>}</label>; }
function Select({ label, options, value, onChange }) { return <label className="block text-sm font-medium">{label}<select className="input mt-2" value={value} onChange={(e) => onChange(e.target.value)}>{options.map((option) => <option key={option}>{option}</option>)}</select></label>; }
function Alert({ children, tone = "amber" }) { return <div className={`mb-5 rounded-xl border p-4 text-sm ${tone === "rose" ? "border-rose-200 bg-rose-50 text-rose-800" : "border-amber-200 bg-amber-50 text-amber-800"}`}>{children}</div>; }
