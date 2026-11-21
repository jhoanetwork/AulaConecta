import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import {
  ArrowRight,
  BarChart3,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  CircleHelp,
  ClipboardCheck,
  FileText,
  GraduationCap,
  Layers,
  MessageCircle,
  Plus,
  UsersRound,
  Video,
} from "lucide-react";
import { Avatar, Badge, Button, Card, CardHeader, CourseIcon, Empty, Spinner, StatCard } from "../components/ui";
import { api } from "../lib/api";
import { isTeacher, useUser } from "../lib/auth";
import { firstName, fmtDate, fmtLongToday, fmtTime, relative } from "../lib/format";
import type { AgendaItem, Assignment, Consultation, Course, StudentDashboard, TeacherDashboard } from "../lib/types";

function DatePill() {
  return (
    <span className="inline-flex items-center gap-2 rounded-xl bg-brand-50 px-4 py-2 font-medium text-slate-700">
      <CalendarDays className="h-5 w-5" /> {fmtLongToday()}
    </span>
  );
}

function CoursesCard({ courses }: { courses: Course[] }) {
  return (
    <Card>
      <CardHeader
        title="Mis cursos"
        action={
          <Link to="/cursos" className="flex items-center gap-1 text-sm font-semibold text-brand-600">
            Ver todos mis cursos <ArrowRight className="h-4 w-4" />
          </Link>
        }
      />
      <ul className="space-y-3 px-5 pb-5">
        {courses.slice(0, 3).map((c) => (
          <li key={c.id} className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-100 p-3">
            <CourseIcon icon={c.icon} color={c.color} />
            <div className="min-w-0 flex-1">
              <p className="font-bold text-slate-900">{c.name}</p>
              <p className="text-sm text-slate-500">Prof. {c.teacher.full_name}</p>
              {c.progress !== null && (
                <div className="mt-2 flex items-center gap-3">
                  <div className="h-2 flex-1 rounded-full bg-slate-100">
                    <div className="h-2 rounded-full bg-brand-600" style={{ width: `${c.progress}%` }} />
                  </div>
                  <span className="text-sm text-slate-600">{c.progress}%</span>
                </div>
              )}
            </div>
            <Link to={`/consultas?curso=${c.id}`}>
              <Button className="px-3 py-1.5 text-xs">
                Continuar curso <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </li>
        ))}
        {courses.length === 0 && <Empty>No tienes cursos activos.</Empty>}
      </ul>
    </Card>
  );
}

function WeekStrip() {
  const today = new Date();
  const monday = new Date(today);
  monday.setDate(today.getDate() - ((today.getDay() + 6) % 7));
  const days = Array.from({ length: 7 }, (_, i) => {
    const d = new Date(monday);
    d.setDate(monday.getDate() + i);
    return d;
  });
  const names = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
  return (
    <div className="flex items-center gap-1 px-5">
      <ChevronLeft className="h-5 w-5 text-slate-400" />
      <div className="grid flex-1 grid-cols-7 gap-1">
        {days.map((d, i) => {
          const active = d.toDateString() === today.toDateString();
          return (
            <div key={i} className={`rounded-xl py-2 text-center ${active ? "bg-brand-600 text-white" : "border border-slate-100 text-slate-700"}`}>
              <p className="text-[11px]">{names[i]}</p>
              <p className="font-semibold">{d.getDate()}</p>
            </div>
          );
        })}
      </div>
      <ChevronRight className="h-5 w-5 text-slate-400" />
    </div>
  );
}

function AgendaList({ items }: { items: AgendaItem[] }) {
  if (!items.length) return <Empty>No tienes actividades próximas.</Empty>;
  return (
    <ul className="space-y-3 p-5">
      {items.map((a) => (
        <li key={a.id} className="flex gap-4 rounded-xl border border-slate-100 p-4">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-mint-50 text-mint-500">
            <GraduationCap className="h-6 w-6" />
          </span>
          <div>
            <p className="font-semibold text-slate-900">{a.title}</p>
            <p className="text-sm text-slate-500">
              {fmtDate(a.starts_at)}, {fmtTime(a.starts_at)} – {fmtTime(a.ends_at)} · {a.subtitle}
            </p>
            <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
              <Video className="h-3.5 w-3.5" /> {a.modality === "en_linea" ? "En línea" : "Presencial"}
              {a.status !== "aceptada" && <Badge tone="amber">{a.status}</Badge>}
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

const statusBadge: Record<string, { label: string; tone: "green" | "indigo" | "amber" | "slate" }> = {
  en_progreso: { label: "En progreso", tone: "green" },
  pendiente: { label: "Pendiente", tone: "indigo" },
  entregada: { label: "Entregada", tone: "slate" },
  calificada: { label: "Calificada", tone: "slate" },
};

function StudentHome() {
  const user = useUser();
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<StudentDashboard>("/dashboard") });
  const courses = useQuery({ queryKey: ["courses"], queryFn: () => api.get<Course[]>("/courses") });
  const tasks = useQuery({ queryKey: ["assignments"], queryFn: () => api.get<Assignment[]>("/assignments") });
  if (dash.isLoading) return <Spinner />;
  const s = dash.data?.stats;
  const upcoming = (tasks.data ?? []).filter((t) => new Date(t.due_at) >= new Date()).slice(0, 4);

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900">¡Hola, {firstName(user.full_name)}! 👋</h1>
          <p className="mt-1 text-lg text-slate-600">Cada día, un paso más cerca de tus metas.</p>
        </div>
        <DatePill />
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={Layers} label="Cursos activos" value={s?.cursos_activos ?? 0} />
        <StatCard icon={ClipboardCheck} label="Tareas pendientes" value={s?.tareas_pendientes ?? 0} tone="green" />
        <StatCard icon={BarChart3} label="Promedio general" value={s?.promedio_general?.toString().replace(".", ",") ?? "—"} />
        <StatCard icon={CalendarDays} label="Próxima tutoría" value={s?.proxima_tutoria ? fmtTime(s.proxima_tutoria) : "—"} tone="green" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <CoursesCard courses={courses.data ?? []} />
        <Card>
          <CardHeader title="Tu agenda" />
          <WeekStrip />
          <AgendaList items={dash.data?.agenda ?? []} />
        </Card>
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <Card className="overflow-hidden">
          <CardHeader title="Entregas próximas" />
          <div className="overflow-x-auto px-5 pb-5">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-50 text-left text-xs uppercase text-slate-500">
                  <th className="px-3 py-2 font-semibold">Tarea</th>
                  <th className="px-3 py-2 font-semibold">Curso</th>
                  <th className="px-3 py-2 font-semibold">Fecha de entrega</th>
                  <th className="px-3 py-2 font-semibold">Estado</th>
                </tr>
              </thead>
              <tbody>
                {upcoming.map((t) => (
                  <tr key={t.id} className="border-b border-slate-100 last:border-0">
                    <td className="flex items-center gap-2 px-3 py-3 font-semibold text-slate-800">
                      <FileText className="h-4 w-4 text-slate-400" /> {t.title}
                    </td>
                    <td className="px-3 py-3 text-slate-600">{t.course}</td>
                    <td className="px-3 py-3 text-slate-700">{fmtDate(t.due_at)}</td>
                    <td className="px-3 py-3">
                      <Badge tone={statusBadge[t.status ?? "pendiente"].tone}>{statusBadge[t.status ?? "pendiente"].label}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {upcoming.length === 0 && <Empty>No tienes entregas próximas.</Empty>}
          </div>
        </Card>
        <Card className="bg-gradient-to-br from-brand-50 to-violet-50 p-6">
          <h2 className="text-xl font-bold text-slate-900">Tu comunidad te espera</h2>
          <p className="mt-2 max-w-xs text-slate-600">Participa en los foros, comparte ideas y resuelve dudas con tus compañeros.</p>
          <Link to="/consultas?scope=comunidad">
            <Button variant="outline" className="mt-6 bg-white">
              Ir a la comunidad <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </Card>
      </div>
    </>
  );
}

function TeacherHome() {
  const user = useUser();
  const dash = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<TeacherDashboard>("/dashboard") });
  const review = useQuery({
    queryKey: ["to-review"],
    queryFn: () => api.get<{ id: number; student: string; assignment: string; course: string; submitted_at: string }[]>("/submissions/to-review"),
  });
  const consults = useQuery({ queryKey: ["consultations", "mias"], queryFn: () => api.get<Consultation[]>("/consultations?scope=mias") });
  if (dash.isLoading) return <Spinner />;
  const s = dash.data?.stats;

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-slate-900">¡Buen día, {firstName(user.full_name)}!</h1>
          <p className="mt-1 text-lg text-slate-600">Todo lo que necesitas para acompañar a tus estudiantes.</p>
        </div>
        <Link to="/anuncios?nuevo=1">
          <Button className="px-5 py-3">
            <Plus className="h-5 w-5" /> Crear actividad
          </Button>
        </Link>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={Layers} label="Cursos a cargo" value={s?.cursos_a_cargo ?? 0} />
        <StatCard icon={UsersRound} label="Estudiantes" value={s?.estudiantes ?? 0} tone="green" />
        <StatCard icon={ClipboardCheck} label="Por calificar" value={s?.por_calificar ?? 0} />
        <StatCard icon={MessageCircle} label="Consultas abiertas" value={s?.consultas_abiertas ?? 0} tone="green" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <CardHeader title="Rendimiento de tus cursos" />
          <div className="h-72 px-3 pb-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={dash.data?.performance ?? []} barGap={6}>
                <CartesianGrid vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="course" tick={{ fontSize: 12, fill: "#475569" }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 12, fill: "#475569" }} axisLine={false} tickLine={false} />
                <Tooltip formatter={(v) => `${v}%`} cursor={{ fill: "#F1F5F9" }} />
                <Legend iconType="square" />
                <Bar dataKey="entregas" name="Entregas" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                <Bar dataKey="participacion" name="Participación" fill="#34D399" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card>
          <CardHeader title="Agenda de hoy" icon={<CalendarDays className="h-5 w-5" />} />
          <ul className="divide-y divide-slate-100 px-5 pb-5">
            {(dash.data?.agenda ?? []).map((a) => (
              <li key={a.id} className="flex gap-4 py-3">
                <span className="h-fit rounded-lg bg-brand-50 px-3 py-1.5 text-sm font-semibold text-brand-600">{fmtTime(a.starts_at)}</span>
                <div>
                  <p className="font-semibold text-slate-900">{a.title}</p>
                  <p className="text-sm text-slate-500">
                    {a.subtitle} · {fmtDate(a.starts_at)}
                  </p>
                </div>
              </li>
            ))}
            {!dash.data?.agenda.length && <Empty>Sin actividades programadas.</Empty>}
          </ul>
        </Card>
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <Card>
          <CardHeader title="Entregas por revisar" icon={<FileText className="h-5 w-5" />} />
          <div className="overflow-x-auto px-5 pb-5">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-slate-50 text-left text-slate-600">
                  <th className="px-3 py-2 font-semibold">Estudiante</th>
                  <th className="px-3 py-2 font-semibold">Actividad</th>
                  <th className="px-3 py-2 font-semibold">Curso</th>
                  <th className="px-3 py-2 font-semibold">Recibido</th>
                </tr>
              </thead>
              <tbody>
                {(review.data ?? []).map((r) => (
                  <tr key={r.id} className="border-b border-slate-100 last:border-0">
                    <td className="flex items-center gap-2 px-3 py-3 font-semibold">
                      <Avatar name={r.student} size="sm" /> {r.student}
                    </td>
                    <td className="px-3 py-3">{r.assignment}</td>
                    <td className="px-3 py-3">{r.course}</td>
                    <td className="px-3 py-3 text-slate-600">{relative(r.submitted_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {review.data?.length === 0 && <Empty>No hay entregas pendientes de revisión.</Empty>}
          </div>
        </Card>
        <Card>
          <CardHeader title="Consultas recientes" icon={<CircleHelp className="h-5 w-5" />} />
          <ul className="divide-y divide-slate-100 px-5">
            {(consults.data ?? []).filter((c) => c.status !== "resuelta").slice(0, 3).map((c) => (
              <li key={c.id} className="flex gap-3 py-3">
                <Avatar name={c.student.full_name} size="sm" />
                <Link to={`/consultas?id=${c.id}`} className="min-w-0 flex-1">
                  <p className="flex justify-between text-sm font-semibold text-slate-900">
                    {c.student.full_name} <span className="text-xs font-normal text-slate-400">{relative(c.created_at)}</span>
                  </p>
                  <p className="truncate text-sm text-slate-600">{c.title}</p>
                </Link>
              </li>
            ))}
          </ul>
          <Link to="/consultas" className="flex items-center gap-1 px-5 py-4 text-sm font-semibold text-brand-600">
            Ver consultas <ArrowRight className="h-4 w-4" />
          </Link>
        </Card>
      </div>
    </>
  );
}

export default function Dashboard() {
  const user = useUser();
  return isTeacher(user) ? <TeacherHome /> : <StudentHome />;
}

export function CoursesPage() {
  const courses = useQuery({ queryKey: ["courses"], queryFn: () => api.get<Course[]>("/courses") });
  if (courses.isLoading) return <Spinner />;
  return (
    <>
      <h1 className="mb-6 text-3xl font-extrabold text-slate-900">Mis cursos</h1>
      <CoursesCard courses={courses.data ?? []} />
      {(courses.data?.length ?? 0) > 3 && (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {courses.data!.slice(3).map((c) => (
            <Card key={c.id} className="flex items-center gap-4 p-4">
              <CourseIcon icon={c.icon} color={c.color} />
              <div>
                <p className="font-bold">{c.name}</p>
                <p className="text-sm text-slate-500">Prof. {c.teacher.full_name}</p>
              </div>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
