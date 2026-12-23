import { useState } from "react";
import { AppShell } from "./components";

const messages = {
  en: {
    title: "Human support", description: "Choose whether to contact someone for support.",
    language: "Support language", heading: "Your options",
    trusted: "Consider talking with someone you trust or contacting your campus counseling service directly.",
    urgent: "If you are in immediate danger, contact your local emergency services.",
    privacy: "Opening this page does not send a request or share your check-ins. You decide what to share with another person.",
    boundary: "MINDFUL AI does not provide a diagnosis or contact anyone on your behalf.",
  },
  es: {
    title: "Apoyo humano", description: "Elige si deseas contactar a alguien para recibir apoyo.",
    language: "Idioma del apoyo", heading: "Tus opciones",
    trusted: "Considera hablar con alguien de confianza o contactar directamente con el servicio de orientación de tu campus.",
    urgent: "Si estás en peligro inmediato, contacta con los servicios de emergencia locales.",
    privacy: "Abrir esta página no envía solicitudes ni comparte tus respuestas. Tú decides qué compartir con otra persona.",
    boundary: "MINDFUL AI no ofrece diagnósticos ni contacta a nadie en tu nombre.",
  },
};

export function SupportResources() {
  const [language, setLanguage] = useState("en");
  const copy = messages[language];
  return <AppShell><section lang={language} aria-labelledby="support-title" className="mx-auto w-full max-w-2xl">
    <h1 id="support-title" className="text-3xl font-bold">{copy.title}</h1>
    <p className="mt-2 text-slate-600">{copy.description}</p>
    <label className="mt-6 block font-semibold" htmlFor="support-language">{copy.language}</label>
    <select id="support-language" className="input mt-2" value={language} onChange={(event) => setLanguage(event.target.value)}>
      <option value="en" lang="en">English</option><option value="es" lang="es">Español</option>
    </select>
    <div className="card mt-6 space-y-3">
      <h2 className="text-xl font-bold">{copy.heading}</h2>
      <p>{copy.trusted}</p><p>{copy.urgent}</p>
      <p>{copy.privacy}</p><p>{copy.boundary}</p>
    </div>
  </section></AppShell>;
}
