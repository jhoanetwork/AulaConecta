import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowRight, Bot, BrainCircuit, Cpu, Database, Flame, Gauge, Lightbulb, MessageCircle, ShieldCheck, Sparkles } from "lucide-react";
import { Card, CardHeader, PageHeader, Spinner, StatCard } from "../components/ui";
import { api } from "../lib/api";
import { isTeacher, useUser } from "../lib/auth";
import type { AIInsights, ModelCard } from "../lib/types";

const MODEL_LABEL: Record<string, string> = {
  curso: "Asignatura de la consulta",
  urgencia: "Urgencia de la consulta",
  intencion: "Intención del mensaje (AulaBot)",
};

const INTENT_NAMES: Record<string, string> = {
  saludo: "Saludo", ayuda: "Ayuda", entregas: "Entregas", tutorias: "Tutorías", anuncios: "Anuncios",
  mensajes: "Mensajes", progreso: "Progreso", duda_academica: "Dudas", despedida: "Despedida",
};

const pct = (v: number | null | undefined) => (v == null ? "—" : `${Math.round(v * 100)}%`);

function Pipeline() {
  const steps = [
    { icon: MessageCircle, title: "Entrada", text: "Texto de la duda o del mensaje a AulaBot + cursos del usuario." },
    { icon: Cpu, title: "Procesamiento", text: "Normalización → TF-IDF (palabras y caracteres) → Regresión logística + similitud coseno." },
    { icon: Lightbulb, title: "Salida", text: "Asignatura sugerida, urgencia, intención, respuestas parecidas y acciones." },
    { icon: Gauge, title: "Impacto", text: "Dudas resueltas sin esperar al docente y bandeja priorizada por urgencia." },
  ];
  return (
    <div className="grid gap-3 md:grid-cols-4">
      {steps.map((s, i) => (
        <div key={s.title} className="relative rounded-2xl border border-brand-100 bg-white p-4 shadow-card">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-brand-50 text-brand-600">
            <s.icon className="h-5 w-5" />
          </span>
          <p className="mt-2 font-bold text-slate-900">
            {i + 1}. {s.title}
          </p>
          <p className="text-sm text-slate-600">{s.text}</p>
          {i < steps.length - 1 && <ArrowRight className="absolute -right-3 top-1/2 hidden h-5 w-5 -translate-y-1/2 text-brand-400 md:block" />}
        </div>
      ))}
    </div>
  );
}

export default function AIPanel() {
  const user = useUser();
  const model = useQuery({ queryKey: ["ai-model"], queryFn: () => api.get<{ algoritmo: string; datos_externos: boolean; modelos: ModelCard[] }>("/ai/model") });
  const insights = useQuery({ queryKey: ["ai-insights"], queryFn: () => api.get<AIInsights>("/ai/insights"), enabled: isTeacher(user) });
  const i = insights.data;
  const intents = Object.entries(i?.intenciones ?? {}).map(([name, value]) => ({ name: INTENT_NAMES[name] ?? name, value }));

  return (
    <>
      <PageHeader title="Inteligencia artificial" subtitle="Cómo funciona AulaBot y qué impacto está teniendo en la comunicación académica." />
      <Pipeline />

      {isTeacher(user) && (
        <>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={Bot} label="Conversaciones con AulaBot" value={i?.conversaciones_aulabot ?? 0} />
            <StatCard icon={Lightbulb} label="Dudas resueltas por sugerencia" value={i?.dudas_resueltas_por_sugerencia ?? 0} tone="green" />
            <StatCard icon={Gauge} label="Tasa de autoservicio" value={pct(i?.tasa_autoservicio)} tone="violet" />
            <StatCard icon={Flame} label="Consultas urgentes abiertas" value={i?.consultas_urgentes_abiertas ?? 0} tone="amber" />
          </div>
          <div className="mt-6 grid gap-6 xl:grid-cols-2">
            <Card>
              <CardHeader title="¿Qué le preguntan a AulaBot?" icon={<MessageCircle className="h-5 w-5" />} />
              <div className="h-64 px-3 pb-4">
                {insights.isLoading ? (
                  <Spinner />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={intents}>
                      <CartesianGrid vertical={false} stroke="#E2E8F0" />
                      <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#475569" }} axisLine={false} tickLine={false} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "#475569" }} axisLine={false} tickLine={false} />
                      <Tooltip cursor={{ fill: "#F1F5F9" }} />
                      <Bar dataKey="value" name="Mensajes" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </Card>
            <Card className="p-5">
              <h2 className="flex items-center gap-2 text-lg font-bold">
                <Sparkles className="h-5 w-5" /> Calidad percibida
              </h2>
              <ul className="mt-3 space-y-2 text-sm text-slate-700">
                <li>Confianza promedio del modelo de intención: <strong>{pct(i?.confianza_promedio)}</strong></li>
                <li>Respuestas marcadas como útiles: <strong>{i?.respuestas_utiles ?? 0}</strong> · no útiles: <strong>{i?.respuestas_no_utiles ?? 0}</strong></li>
                <li>Veces que el asistente analizó una consulta: <strong>{i?.asistencias_consulta ?? 0}</strong></li>
                <li>
                  Urgencia de las consultas de tus cursos:{" "}
                  {Object.entries(i?.urgencia_consultas ?? {}).map(([k, v]) => (
                    <span key={k} className="mr-2 rounded bg-slate-100 px-1.5 py-0.5">
                      {k}: {v}
                    </span>
                  ))}
                </li>
              </ul>
            </Card>
          </div>
        </>
      )}

      <Card className="mt-6 p-5">
        <h2 className="flex items-center gap-2 text-lg font-bold">
          <BrainCircuit className="h-5 w-5" /> Ficha técnica de los modelos
        </h2>
        <p className="mt-1 text-sm text-slate-600">{model.data?.algoritmo}</p>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 text-left text-slate-600">
                <th className="px-3 py-2">Modelo</th>
                <th className="px-3 py-2">Ejemplos de entrenamiento</th>
                <th className="px-3 py-2">Clases</th>
                <th className="px-3 py-2">Precisión (validación cruzada)</th>
                <th className="px-3 py-2">Vocabulario</th>
              </tr>
            </thead>
            <tbody>
              {model.data?.modelos.map((m) => (
                <tr key={m.nombre} className="border-b border-slate-100">
                  <td className="px-3 py-2 font-semibold">{MODEL_LABEL[m.nombre] ?? m.nombre}</td>
                  <td className="px-3 py-2">{m.ejemplos}</td>
                  <td className="px-3 py-2 text-slate-600">{m.clases.join(", ")}</td>
                  <td className="px-3 py-2">{pct(m.precision_validacion_cruzada)}</td>
                  <td className="px-3 py-2">{m.vocabulario.toLocaleString("es-CO")} rasgos</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <p className="flex gap-2 rounded-xl bg-mint-50 p-3 text-sm text-mint-700">
            <ShieldCheck className="h-5 w-5 shrink-0" />
            El texto no sale de AulaConecta: los modelos corren dentro de la app y AulaBot solo consulta información que el usuario ya puede ver.
          </p>
          <p className="flex gap-2 rounded-xl bg-slate-50 p-3 text-sm text-slate-600">
            <Database className="h-5 w-5 shrink-0" />
            Del uso solo se guarda la intención detectada y la confianza (nunca el mensaje), para medir el impacto.
          </p>
        </div>
      </Card>
    </>
  );
}
