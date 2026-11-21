import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, CircleCheck, Clock, Download, Flame, Image, Lightbulb, MessageCircle, MessageSquare, Plus, Search, Sparkles, UserRound, X } from "lucide-react";
import { Avatar, Badge, Button, Card, CourseIcon, Empty, PageHeader, Spinner, StatCard, inputCls } from "../components/ui";
import { api, fileUrl } from "../lib/api";
import { isTeacher, useUser } from "../lib/auth";
import { fmtSize, fmtTime, isToday, relative } from "../lib/format";
import type { AssistResult, Attachment, Consultation, ConsultationStatus, Course } from "../lib/types";

const statusUi: Record<ConsultationStatus, { label: string; tone: "amber" | "green" | "sky"; icon: React.ReactNode }> = {
  en_revision: { label: "En revisión", tone: "amber", icon: <Clock className="h-3 w-3" /> },
  resuelta: { label: "Resuelta", tone: "green", icon: <CircleCheck className="h-3 w-3" /> },
  abierta: { label: "Abierta", tone: "sky", icon: <span className="h-2.5 w-2.5 rounded-full border-2 border-current" /> },
};

const urgencyUi = {
  alta: { label: "Urgencia alta", cls: "bg-rose-50 text-rose-700" },
  media: { label: "Urgencia media", cls: "bg-amber-50 text-amber-700" },
  baja: { label: "Urgencia baja", cls: "bg-slate-100 text-slate-600" },
} as const;

export function UrgencyBadge({ level, confidence }: { level: "alta" | "media" | "baja"; confidence?: number | null }) {
  const u = urgencyUi[level];
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-lg px-2 py-0.5 text-xs font-semibold ${u.cls}`} title="Estimado por la IA de AulaConecta">
      {level === "alta" ? <Flame className="h-3 w-3" /> : <Sparkles className="h-3 w-3" />}
      {u.label}
      {confidence != null && <span className="font-normal opacity-70">· {Math.round(confidence * 100)}%</span>}
    </span>
  );
}

/** Panel del componente de IA mientras el estudiante redacta su duda. */
function AssistPanel({
  text,
  courseId,
  onApplyCourse,
  onResolved,
}: {
  text: string;
  courseId: string;
  onApplyCourse: (id: number) => void;
  onResolved: () => void;
}) {
  const [result, setResult] = useState<AssistResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [applied, setApplied] = useState(false);

  useEffect(() => {
    if (text.trim().length < 12) {
      setResult(null);
      return;
    }
    setLoading(true);
    const timer = setTimeout(() => {
      api
        .post<AssistResult>("/ai/consultation-assist", { text })
        .then(setResult)
        .catch(() => setResult(null))
        .finally(() => setLoading(false));
    }, 700);
    return () => clearTimeout(timer);
  }, [text]);

  // Si el estudiante aún no eligió curso, aplicamos la sugerencia automáticamente (puede cambiarla).
  useEffect(() => {
    if (!applied && !courseId && result?.course?.id && result.course.confidence >= 0.4) {
      onApplyCourse(result.course.id);
      setApplied(true);
    }
  }, [result, courseId, applied, onApplyCourse]);

  if (!result?.ready && !loading) {
    return (
      <p className="flex items-center gap-2 rounded-xl bg-brand-50/60 px-4 py-3 text-sm text-brand-700">
        <Bot className="h-4 w-4" /> Escribe tu duda y AulaBot sugerirá la asignatura, estimará la urgencia y buscará respuestas ya dadas.
      </p>
    );
  }
  return (
    <div className="space-y-3 rounded-2xl border border-brand-100 bg-gradient-to-br from-brand-50 to-violet-50 p-4" aria-live="polite">
      <p className="flex items-center gap-2 text-sm font-bold text-brand-700">
        <Sparkles className="h-4 w-4" /> AulaBot analizó tu duda {loading && <span className="font-normal text-slate-500">· analizando…</span>}
      </p>
      {result?.course && result.urgency && (
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="rounded-lg bg-white px-2 py-1 shadow-card">
            Asignatura sugerida: <strong>{result.course.name}</strong> ({Math.round(result.course.confidence * 100)}%)
          </span>
          {result.course.id && String(result.course.id) !== courseId && (
            <button type="button" className="text-xs font-semibold text-brand-600 underline" onClick={() => onApplyCourse(result.course!.id!)}>
              Usar esta asignatura
            </button>
          )}
          <UrgencyBadge level={result.urgency.label} confidence={result.urgency.confidence} />
          {result.course.keywords.length > 0 && (
            <span className="text-xs text-slate-500">Palabras clave: {result.course.keywords.join(", ")}</span>
          )}
          {result.urgency.signals.length > 0 && (
            <span className="text-xs text-slate-500">Señales de plazo: {result.urgency.signals.join(", ")}</span>
          )}
        </div>
      )}
      {!!result?.similar?.length && (
        <div>
          <p className="mb-2 flex items-center gap-1 text-sm font-semibold text-slate-700">
            <Lightbulb className="h-4 w-4 text-amber-500" /> ¿Tu duda ya fue respondida?
          </p>
          <ul className="space-y-2">
            {result.similar.map((s) => (
              <li key={`${s.kind}-${s.id}`} className="rounded-xl bg-white p-3 shadow-card">
                <p className="flex justify-between gap-2 text-sm font-semibold text-slate-800">
                  {s.title}
                  <span className="shrink-0 text-xs font-normal text-slate-400">similitud {Math.round(s.score * 100)}%</span>
                </p>
                <p className="text-xs text-slate-500">{s.kind === "consulta" ? "Consulta resuelta" : "Anuncio"} · {s.subtitle}</p>
                <p className="mt-1 line-clamp-3 text-sm text-slate-600">{s.answer}</p>
                <button
                  type="button"
                  className="mt-2 text-xs font-semibold text-mint-700"
                  onClick={() => {
                    api.post("/ai/feedback", { kind: "sugerencia_util", label: s.kind }).catch(() => undefined);
                    onResolved();
                  }}
                >
                  ✓ ¡Esto resolvió mi duda!
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

const when = (iso: string) => (isToday(iso) ? `Hoy ${fmtTime(iso)}` : relative(iso));

function NewConsultation({ onDone }: { onDone: (id?: number) => void }) {
  const qc = useQueryClient();
  const courses = useQuery({ queryKey: ["courses"], queryFn: () => api.get<Course[]>("/courses") });
  const [form, setForm] = useState({ course_id: "", title: "", body: "", is_public: true });
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: async () => {
      const attachment_id = file ? (await api.upload<Attachment>(file)).id : undefined;
      return api.post<Consultation>("/consultations", { ...form, course_id: Number(form.course_id), attachment_id });
    },
    onSuccess: (c) => {
      qc.invalidateQueries({ queryKey: ["consultations"] });
      onDone(c.id);
    },
    onError: (e) => setError(e.message),
  });
  return (
    <Card className="mb-6 p-5">
      <form
        className="space-y-4"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          create.mutate();
        }}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold">Nueva consulta</h2>
          <button type="button" aria-label="Cerrar" onClick={() => onDone()}>
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <select className={inputCls} required value={form.course_id} onChange={(e) => setForm({ ...form, course_id: e.target.value })}>
            <option value="">Selecciona la asignatura</option>
            {courses.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          <input className={inputCls} required minLength={5} placeholder="Escribe tu pregunta en una línea" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        </div>
        <textarea className={`${inputCls} min-h-28`} required minLength={5} placeholder="Describe tu duda con detalle" value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />
        <AssistPanel
          text={`${form.title} ${form.body}`}
          courseId={form.course_id}
          onApplyCourse={(id) => setForm((f) => ({ ...f, course_id: String(id) }))}
          onResolved={() => onDone()}
        />
        <div className="flex flex-wrap items-center gap-6 text-sm">
          <input type="file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          <label className="flex items-center gap-2">
            <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={form.is_public} onChange={(e) => setForm({ ...form, is_public: e.target.checked })} />
            Visible para mis compañeros (Comunidad)
          </label>
        </div>
        {error && <p className="text-sm text-rose-600">{error}</p>}
        <Button type="submit" disabled={create.isPending}>
          Enviar consulta
        </Button>
      </form>
    </Card>
  );
}

function Detail({ id }: { id: number }) {
  const user = useUser();
  const qc = useQueryClient();
  const [body, setBody] = useState("");
  const detail = useQuery({ queryKey: ["consultation", id], queryFn: () => api.get<Consultation>(`/consultations/${id}`) });
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["consultation", id] });
    qc.invalidateQueries({ queryKey: ["consultations"] });
  };
  const reply = useMutation({
    mutationFn: () => api.post(`/consultations/${id}/replies`, { body }),
    onSuccess: () => {
      setBody("");
      refresh();
    },
  });
  const setStatus = useMutation({
    mutationFn: (status: ConsultationStatus) => api.patch(`/consultations/${id}/status`, { status }),
    onSuccess: refresh,
  });
  if (detail.isLoading || !detail.data) return <Spinner />;
  const c = detail.data;
  const canClose = c.status !== "resuelta" && (isTeacher(user) || c.student.id === user.id);

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto p-5">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="slate">#{c.code}</Badge>
          <Badge tone={statusUi[c.status].tone} icon={statusUi[c.status].icon}>
            {statusUi[c.status].label}
          </Badge>
          {c.ai_urgency && <UrgencyBadge level={c.ai_urgency} confidence={c.ai_urgency_confidence} />}
          {canClose && (
            <button className="ml-auto text-sm font-semibold text-mint-700" onClick={() => setStatus.mutate("resuelta")}>
              Marcar como resuelta
            </button>
          )}
        </div>
        <h2 className="mt-3 text-2xl font-bold text-slate-900">{c.title}</h2>
        <div className="mt-3 flex items-center gap-3">
          <Avatar name={c.student.full_name} />
          <div>
            <p className="font-semibold">{c.student.full_name}</p>
            <p className="text-sm text-slate-500">{when(c.created_at)}</p>
          </div>
        </div>
        <p className="mt-3 whitespace-pre-wrap text-slate-700">{c.body}</p>
        {c.attachment && (
          <a href={fileUrl(c.attachment.id)} className="mt-3 inline-flex items-center gap-3 rounded-xl border border-slate-200 p-3 hover:bg-slate-50">
            <Image className="h-5 w-5 text-slate-500" />
            <span>
              <span className="block text-sm font-semibold">{c.attachment.filename}</span>
              <span className="text-xs text-slate-500">{fmtSize(c.attachment.size_bytes)}</span>
            </span>
            <Download className="ml-4 h-4 w-4" />
          </a>
        )}
        <h3 className="mt-6 border-t border-slate-100 pt-4 font-bold">Respuestas ({c.replies?.length ?? 0})</h3>
        <ul className="mt-3 space-y-4">
          {c.replies?.map((r) => {
            const fromTeacher = r.author.role !== "estudiante";
            return (
              <li key={r.id}>
                <div className="flex items-center gap-3">
                  <Avatar name={r.author.full_name} />
                  <p className="font-semibold">
                    {r.author.full_name} {fromTeacher && <Badge>Docente</Badge>}
                    <span className="block text-sm font-normal text-slate-500">{when(r.created_at)}</span>
                  </p>
                </div>
                <div className={`mt-2 rounded-xl p-4 ${fromTeacher ? "border border-mint-100 bg-mint-50" : "bg-slate-50"}`}>
                  {fromTeacher && (
                    <p className="mb-1 flex items-center gap-1 text-sm font-semibold text-mint-700">
                      <CircleCheck className="h-4 w-4" /> Respuesta del docente
                    </p>
                  )}
                  <p className="whitespace-pre-wrap text-slate-700">{r.body}</p>
                </div>
              </li>
            );
          })}
        </ul>
      </div>
      <form
        className="flex gap-2 border-t border-slate-100 p-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (body.trim()) reply.mutate();
        }}
      >
        <label className="relative flex-1">
          <span className="sr-only">Respuesta</span>
          <MessageSquare className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className={`${inputCls} pl-9`} placeholder="Añade una respuesta..." value={body} onChange={(e) => setBody(e.target.value)} />
        </label>
        <Button type="submit" disabled={!body.trim() || reply.isPending}>
          Enviar respuesta
        </Button>
      </form>
    </div>
  );
}

export default function Consultations() {
  const user = useUser();
  const [params, setParams] = useSearchParams();
  const [scope, setScope] = useState<"mias" | "comunidad">(params.get("scope") === "comunidad" ? "comunidad" : "mias");
  const [courseId, setCourseId] = useState(params.get("curso") ?? "");
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(params.get("nueva") === "1");
  const selectedId = Number(params.get("id")) || undefined;

  const courses = useQuery({ queryKey: ["courses"], queryFn: () => api.get<Course[]>("/courses") });
  const summary = useQuery({ queryKey: ["consultations", "summary"], queryFn: () => api.get<{ todas: number; abiertas: number; resueltas: number }>("/consultations/summary") });
  const qs = new URLSearchParams({ scope, ...(courseId && { course_id: courseId }), ...(q && { q }) });
  const list = useQuery({ queryKey: ["consultations", scope, courseId, q], queryFn: () => api.get<Consultation[]>(`/consultations?${qs}`) });
  // Docentes: la IA prioriza la bandeja (abiertas con urgencia alta primero).
  const rank = (c: Consultation) => (c.status === "resuelta" ? 3 : { alta: 0, media: 1, baja: 2 }[c.ai_urgency ?? "media"]);
  const items = isTeacher(user) ? [...(list.data ?? [])].sort((a, b) => rank(a) - rank(b)) : list.data;
  const active = selectedId ?? items?.[0]?.id;

  return (
    <>
      <PageHeader
        title="Consultas académicas"
        subtitle="Resuelve tus dudas y sigue avanzando."
        action={
          !isTeacher(user) && (
            <Button onClick={() => setCreating(true)}>
              <Plus className="h-4 w-4" /> Nueva consulta
            </Button>
          )
        }
      />
      {creating && (
        <NewConsultation
          onDone={(id) => {
            setCreating(false);
            if (id) setParams({ id: String(id) });
          }}
        />
      )}
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard icon={MessageCircle} label="Todas" value={summary.data?.todas ?? 0} />
        <StatCard icon={Clock} label="Abiertas" value={summary.data?.abiertas ?? 0} tone="amber" />
        <StatCard icon={CircleCheck} label="Resueltas" value={summary.data?.resueltas ?? 0} tone="green" />
      </div>
      <div className="mt-6 flex gap-6 border-b border-slate-200">
        {(["mias", "comunidad"] as const).map((s) => (
          <button key={s} onClick={() => setScope(s)} className={`-mb-px border-b-2 px-2 pb-2 font-semibold ${scope === s ? "border-brand-600 text-brand-600" : "border-transparent text-slate-600"}`}>
            {s === "mias" ? (isTeacher(user) ? "Consultas de mis cursos" : "Mis consultas") : "Comunidad"}
          </button>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-3">
        <label className="relative w-full max-w-sm">
          <span className="sr-only">Buscar una consulta</span>
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className={`${inputCls} pl-9`} placeholder="Buscar una consulta" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <div className="w-60">
          <select className={inputCls} value={courseId} onChange={(e) => setCourseId(e.target.value)} aria-label="Filtrar por curso">
            <option value="">Todos los cursos</option>
            {courses.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-[380px_1fr]">
        <ul className="space-y-3">
          {list.isLoading && <Spinner />}
          {items?.map((c) => (
            <li key={c.id}>
              <button
                onClick={() => setParams({ id: String(c.id) })}
                className={`w-full rounded-2xl border bg-white p-4 text-left shadow-card ${active === c.id ? "border-brand-400 ring-1 ring-brand-400" : "border-slate-200"}`}
              >
                <p className="font-bold text-slate-900">{c.title}</p>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2 rounded-lg bg-slate-50 px-2 py-1 text-sm text-slate-700">
                    <CourseIcon icon={c.course.icon} color={c.course.color} size="sm" /> {c.course.name}
                  </span>
                  <Badge tone={statusUi[c.status].tone} icon={statusUi[c.status].icon}>
                    {statusUi[c.status].label}
                  </Badge>
                </div>
                <p className="mt-2 flex justify-between text-sm text-slate-500">
                  <span className="flex items-center gap-1">
                    <UserRound className="h-4 w-4" /> {c.teacher ? `${c.teacher.full_name} (asignada)` : "Sin asignar"}
                  </span>
                  {relative(c.created_at)}
                </p>
                <p className="mt-1 flex items-center justify-between gap-1 text-sm text-slate-500">
                  <span className="flex items-center gap-1">
                    <MessageSquare className="h-4 w-4" /> {c.reply_count} respuestas
                  </span>
                  {c.ai_urgency && c.status !== "resuelta" && <UrgencyBadge level={c.ai_urgency} />}
                </p>
              </button>
            </li>
          ))}
          {list.data?.length === 0 && (
            <Card>
              <Empty>No hay consultas aquí todavía.</Empty>
            </Card>
          )}
        </ul>
        <Card className="min-h-[480px] overflow-hidden">{active ? <Detail key={active} id={active} /> : <Empty>Selecciona una consulta.</Empty>}</Card>
      </div>
    </>
  );
}
