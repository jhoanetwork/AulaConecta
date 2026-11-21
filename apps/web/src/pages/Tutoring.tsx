import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, CalendarDays, ChevronLeft, ChevronRight, Info, UserRound, Video } from "lucide-react";
import { Avatar, Badge, Button, Card, Empty, PageHeader, Spinner, inputCls } from "../components/ui";
import { api } from "../lib/api";
import { isTeacher, useUser } from "../lib/auth";
import { fmtDate, fmtTime, isToday } from "../lib/format";
import type { Booking, BookingStatus, Course, Slot } from "../lib/types";

const statusTone: Record<BookingStatus, "green" | "amber" | "indigo" | "rose" | "slate"> = {
  aceptada: "green",
  solicitada: "indigo",
  reprogramada: "amber",
  rechazada: "rose",
  cancelada: "slate",
};

const HOURS = [9, 10, 11, 12, 13, 14, 15, 16];
const DAY_NAMES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

function mondayOf(offsetWeeks: number) {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7) + offsetWeeks * 7);
  return d;
}

const sameDay = (a: Date, b: Date) => a.toDateString() === b.toDateString();
const colors = ["border-mint-500 bg-mint-50", "border-violet-500 bg-violet-50", "border-brand-600 bg-brand-50"];

function WeekCalendar({ bookings, teacherView }: { bookings: Booking[]; teacherView: boolean }) {
  const [week, setWeek] = useState(0);
  const monday = mondayOf(week);
  const days = DAY_NAMES.map((_, i) => {
    const d = new Date(monday);
    d.setDate(monday.getDate() + i);
    return d;
  });
  const visible = bookings.filter((b) => b.status !== "rechazada" && b.status !== "cancelada");
  const label = `${days[0].getDate()}–${days[6].getDate()} de ${days[6].toLocaleDateString("es-CO", { month: "long", year: "numeric" })}`;

  return (
    <Card className="overflow-hidden">
      <div className="flex items-center gap-2 p-4">
        <button className="rounded-lg border p-1.5" aria-label="Semana anterior" onClick={() => setWeek((w) => w - 1)}>
          <ChevronLeft className="h-4 w-4" />
        </button>
        <button className="rounded-lg border p-1.5" aria-label="Semana siguiente" onClick={() => setWeek((w) => w + 1)}>
          <ChevronRight className="h-4 w-4" />
        </button>
        <h2 className="ml-2 text-lg font-bold">{label}</h2>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] table-fixed border-t border-slate-100 text-sm">
          <thead>
            <tr className="bg-slate-50">
              <th className="w-16" />
              {days.map((d, i) => (
                <th key={i} className="border-l border-slate-100 py-2 font-semibold text-slate-700">
                  {DAY_NAMES[i]} {d.getDate()}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {HOURS.map((h) => (
              <tr key={h} className="h-12 border-t border-slate-100">
                <td className="px-2 text-slate-500">{String(h).padStart(2, "0")}:00</td>
                {days.map((d, i) => {
                  const b = visible.find((x) => {
                    const s = new Date(x.starts_at);
                    return sameDay(s, d) && s.getHours() === h;
                  });
                  return (
                    <td key={i} className="border-l border-slate-100 p-1 align-top">
                      {b && (
                        <div className={`rounded-md border-l-4 px-2 py-1 ${colors[b.course.id % colors.length]}`}>
                          <p className="truncate text-xs font-semibold">{b.reason || b.course.name}</p>
                          <p className="truncate text-[11px] text-slate-500">{teacherView ? b.student.full_name : b.teacher.full_name}</p>
                        </div>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

function BookingForm() {
  const qc = useQueryClient();
  const courses = useQuery({ queryKey: ["courses"], queryFn: () => api.get<Course[]>("/courses") });
  const [courseId, setCourseId] = useState<number | null>(null);
  const course = courses.data?.find((c) => c.id === courseId) ?? courses.data?.[0];
  const slots = useQuery({
    queryKey: ["slots", course?.teacher.id],
    queryFn: () => api.get<Slot[]>(`/tutoring/slots?teacher_id=${course!.teacher.id}`),
    enabled: !!course,
  });
  const days = useMemo(() => {
    const map = new Map<string, Slot[]>();
    for (const s of slots.data ?? []) {
      const key = new Date(s.starts_at).toDateString();
      map.set(key, [...(map.get(key) ?? []), s]);
    }
    return [...map.entries()].slice(0, 5);
  }, [slots.data]);
  const [dayKey, setDayKey] = useState<string | null>(null);
  const [slotId, setSlotId] = useState<number | null>(null);
  const [modality, setModality] = useState<"en_linea" | "presencial">("en_linea");
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const activeDay = days.find(([k]) => k === dayKey) ?? days[0];

  const book = useMutation({
    mutationFn: () => api.post("/tutoring/bookings", { slot_id: slotId, course_id: course!.id, modality, reason }),
    onSuccess: () => {
      setMsg("¡Solicitud enviada! Te avisaremos cuando el docente responda.");
      setSlotId(null);
      setReason("");
      qc.invalidateQueries({ queryKey: ["bookings"] });
      qc.invalidateQueries({ queryKey: ["slots"] });
    },
    onError: (e) => setMsg(e.message),
  });

  return (
    <Card className="p-5">
      <h2 className="text-lg font-bold">Encuentra tu próxima tutoría</h2>
      <label className="mt-4 block text-sm font-semibold">
        Curso
        <span className="relative mt-1 block">
          <BookOpen className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <select className={`${inputCls} pl-9`} value={course?.id ?? ""} onChange={(e) => { setCourseId(Number(e.target.value)); setSlotId(null); setDayKey(null); }}>
            {courses.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </span>
      </label>
      <p className="mt-3 text-sm font-semibold">Docente</p>
      <p className="mt-1 flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2.5 text-sm">
        <UserRound className="h-4 w-4 text-slate-400" /> {course?.teacher.full_name ?? "—"}
      </p>
      <p className="mt-3 text-sm font-semibold">Fecha</p>
      <div className="mt-1 flex flex-wrap gap-2">
        {days.map(([k, list]) => {
          const d = new Date(list[0].starts_at);
          const active = activeDay?.[0] === k;
          return (
            <button key={k} onClick={() => { setDayKey(k); setSlotId(null); }} className={`rounded-xl border px-3 py-1.5 text-center text-xs ${active ? "border-brand-600 bg-brand-600 text-white" : "border-slate-200"}`}>
              <span className="block">{d.toLocaleDateString("es-CO", { weekday: "short" })}</span>
              <span className="font-semibold">{d.getDate()} {d.toLocaleDateString("es-CO", { month: "short" }).replace(".", "")}</span>
            </button>
          );
        })}
        {!slots.isLoading && days.length === 0 && <p className="text-sm text-slate-500">Sin horarios disponibles.</p>}
      </div>
      <p className="mt-3 text-sm font-semibold">Horarios disponibles</p>
      <div className="mt-1 flex flex-wrap gap-2">
        {activeDay?.[1].map((s) => (
          <button key={s.id} onClick={() => setSlotId(s.id)} className={`rounded-xl border px-5 py-2 text-sm ${slotId === s.id ? "border-brand-600 bg-brand-600 text-white" : "border-slate-200"}`}>
            {fmtTime(s.starts_at)}
          </button>
        ))}
      </div>
      <label className="mt-3 block text-sm font-semibold">
        Modalidad
        <select className={`${inputCls} mt-1`} value={modality} onChange={(e) => setModality(e.target.value as "en_linea" | "presencial")}>
          <option value="en_linea">En línea</option>
          <option value="presencial">Presencial</option>
        </select>
      </label>
      <label className="mt-3 block text-sm font-semibold">
        Motivo de la tutoría
        <textarea className={`${inputCls} mt-1`} rows={2} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="¿Qué quieres revisar?" />
      </label>
      <Button className="mt-4 w-full py-3" disabled={!slotId || book.isPending} onClick={() => book.mutate()}>
        Confirmar reserva
      </Button>
      <p className="mt-3 flex items-center gap-2 text-sm text-slate-500">
        <Info className="h-4 w-4" /> {msg ?? "Recibirás un recordatorio antes de tu sesión."}
      </p>
    </Card>
  );
}

function TeacherPanel({ bookings }: { bookings: Booking[] }) {
  const qc = useQueryClient();
  const [start, setStart] = useState("");
  const [proposal, setProposal] = useState<Record<number, string>>({});
  const refresh = () => qc.invalidateQueries({ queryKey: ["bookings"] });
  const decide = useMutation({
    mutationFn: ({ id, action, at }: { id: number; action: string; at?: string }) =>
      api.post(`/tutoring/bookings/${id}/decision`, { action, proposed_starts_at: at ? new Date(at).toISOString() : null }),
    onSuccess: refresh,
  });
  const publish = useMutation({
    mutationFn: () => {
      const s = new Date(start);
      return api.post("/tutoring/slots", { starts_at: s.toISOString(), ends_at: new Date(s.getTime() + 3600_000).toISOString() });
    },
    onSuccess: () => setStart(""),
  });
  const pending = bookings.filter((b) => b.status === "solicitada");

  return (
    <div className="space-y-6">
      <Card className="p-5">
        <h2 className="text-lg font-bold">Solicitudes pendientes</h2>
        <ul className="mt-3 space-y-3">
          {pending.map((b) => (
            <li key={b.id} className="rounded-xl border border-slate-100 p-3">
              <div className="flex items-center gap-3">
                <Avatar name={b.student.full_name} size="sm" />
                <div>
                  <p className="font-semibold">{b.student.full_name}</p>
                  <p className="text-sm text-slate-500">
                    {b.course.name} · {fmtDate(b.starts_at)} {fmtTime(b.starts_at)}
                  </p>
                </div>
              </div>
              {b.reason && <p className="mt-2 text-sm text-slate-600">{b.reason}</p>}
              <div className="mt-3 flex flex-wrap gap-2">
                <Button className="px-3 py-1.5" onClick={() => decide.mutate({ id: b.id, action: "aceptar" })}>
                  Aceptar
                </Button>
                <Button variant="ghost" className="px-3 py-1.5" onClick={() => decide.mutate({ id: b.id, action: "rechazar" })}>
                  Rechazar
                </Button>
                <input type="datetime-local" className={`${inputCls} w-auto py-1.5`} value={proposal[b.id] ?? ""} onChange={(e) => setProposal({ ...proposal, [b.id]: e.target.value })} aria-label="Nuevo horario" />
                <Button variant="outline" className="px-3 py-1.5" disabled={!proposal[b.id]} onClick={() => decide.mutate({ id: b.id, action: "proponer", at: proposal[b.id] })}>
                  Proponer otro horario
                </Button>
              </div>
            </li>
          ))}
          {pending.length === 0 && <Empty>No tienes solicitudes pendientes.</Empty>}
        </ul>
      </Card>
      <Card className="p-5">
        <h2 className="text-lg font-bold">Publicar disponibilidad</h2>
        <p className="text-sm text-slate-500">Bloques de 1 hora que tus estudiantes podrán reservar.</p>
        <div className="mt-3 flex gap-2">
          <input type="datetime-local" className={inputCls} value={start} onChange={(e) => setStart(e.target.value)} aria-label="Inicio del bloque" />
          <Button disabled={!start || publish.isPending} onClick={() => publish.mutate()}>
            Publicar
          </Button>
        </div>
        {publish.isSuccess && <p className="mt-2 text-sm text-mint-700">Horario publicado.</p>}
      </Card>
    </div>
  );
}

export default function Tutoring() {
  const user = useUser();
  const qc = useQueryClient();
  const bookings = useQuery({ queryKey: ["bookings"], queryFn: () => api.get<Booking[]>("/tutoring/bookings") });
  const respond = useMutation({
    mutationFn: ({ id, accept }: { id: number; accept: boolean }) => api.post(`/tutoring/bookings/${id}/respond`, { accept }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["bookings"] }),
  });
  if (bookings.isLoading) return <Spinner />;
  const all = bookings.data ?? [];
  const next = all.find((b) => b.status === "aceptada" && new Date(b.ends_at) > new Date());
  const proposals = all.filter((b) => b.status === "reprogramada" && b.proposed_starts_at);
  const teacher = isTeacher(user);

  return (
    <>
      <PageHeader title="Tutorías" subtitle="Un espacio para resolver dudas y avanzar contigo." />
      {next && (
        <Card className="mb-6 flex flex-wrap items-center gap-5 border-mint-100 bg-mint-50 p-5">
          <span className="grid h-14 w-14 place-items-center rounded-2xl bg-white text-mint-500">
            <CalendarDays className="h-7 w-7" />
          </span>
          <div className="flex-1">
            <p className="text-xs font-bold uppercase tracking-wide text-mint-700">Tu próxima sesión</p>
            <p className="text-xl font-bold">{next.reason || `Tutoría de ${next.course.name}`}</p>
            <p className="flex items-center gap-1 text-sm text-slate-600">
              {isToday(next.starts_at) ? "Hoy" : fmtDate(next.starts_at)} · {fmtTime(next.starts_at)}–{fmtTime(next.ends_at)} · <Video className="h-4 w-4" />
              {next.modality === "en_linea" ? "En línea" : "Presencial"}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Avatar name={teacher ? next.student.full_name : next.teacher.full_name} />
            <div>
              <p className="font-semibold">{teacher ? next.student.full_name : next.teacher.full_name}</p>
              <p className="text-sm text-slate-500">{teacher ? "Estudiante" : "Docente"}</p>
            </div>
          </div>
          <Button disabled title="El enlace de la sesión se habilita con la integración de videollamada">
            <Video className="h-4 w-4" /> Unirse a la sesión
          </Button>
        </Card>
      )}
      {!teacher &&
        proposals.map((b) => (
          <Card key={b.id} className="mb-4 flex flex-wrap items-center gap-4 border-amber-100 bg-amber-50 p-4">
            <p className="flex-1 text-sm">
              <strong>{b.teacher.full_name}</strong> propuso mover tu tutoría de {b.course.name} al {fmtDate(b.proposed_starts_at!)} a las {fmtTime(b.proposed_starts_at!)}.
            </p>
            <Button className="px-3 py-1.5" onClick={() => respond.mutate({ id: b.id, accept: true })}>
              Aceptar
            </Button>
            <Button variant="ghost" className="px-3 py-1.5" onClick={() => respond.mutate({ id: b.id, accept: false })}>
              Rechazar
            </Button>
          </Card>
        ))}
      <div className="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <div className="space-y-6">
          <WeekCalendar bookings={all} teacherView={teacher} />
          <Card className="p-5">
            <h2 className="text-lg font-bold">Historial de solicitudes</h2>
            <ul className="mt-3 divide-y divide-slate-100">
              {all.map((b) => (
                <li key={b.id} className="flex items-center justify-between gap-3 py-2 text-sm">
                  <span>
                    {b.course.name} · {fmtDate(b.starts_at)} {fmtTime(b.starts_at)} · {teacher ? b.student.full_name : b.teacher.full_name}
                  </span>
                  <Badge tone={statusTone[b.status]}>{b.status}</Badge>
                </li>
              ))}
              {all.length === 0 && <Empty>Aún no tienes tutorías.</Empty>}
            </ul>
          </Card>
        </div>
        {teacher ? <TeacherPanel bookings={all} /> : <BookingForm />}
      </div>
    </>
  );
}
