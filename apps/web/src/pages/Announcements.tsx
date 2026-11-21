import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Bookmark, CalendarDays, Clock, Download, FileText, Landmark, Pin, Plus, TriangleAlert, X } from "lucide-react";
import { Avatar, Badge, Button, Card, Empty, PageHeader, Spinner, inputCls } from "../components/ui";
import { api, fileUrl } from "../lib/api";
import { isTeacher, useUser } from "../lib/auth";
import { fmtDate, fmtSize, fmtTime, relative } from "../lib/format";
import type { Announcement, Attachment, Course } from "../lib/types";

type Filter = "todos" | "institucionales" | "cursos" | "no_leidos";
const filters: { id: Filter; label: string }[] = [
  { id: "todos", label: "Todos" },
  { id: "institucionales", label: "Institucionales" },
  { id: "cursos", label: "Mis cursos" },
  { id: "no_leidos", label: "No leídos" },
];

function PublishForm({ onClose }: { onClose: () => void }) {
  const user = useUser();
  const qc = useQueryClient();
  const courses = useQuery({ queryKey: ["courses"], queryFn: () => api.get<Course[]>("/courses") });
  const [form, setForm] = useState({ title: "", body: "", course_id: "", important: false, event_at: "" });
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);

  const publish = useMutation({
    mutationFn: async () => {
      const attachment_id = file ? (await api.upload<Attachment>(file)).id : undefined;
      return api.post("/announcements", {
        title: form.title,
        body: form.body,
        course_id: form.course_id ? Number(form.course_id) : null,
        important: form.important,
        event_at: form.event_at ? new Date(form.event_at).toISOString() : null,
        attachment_id,
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["announcements"] });
      onClose();
    },
    onError: (e) => setError(e.message),
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    publish.mutate();
  }

  return (
    <Card className="mb-6 p-5">
      <form onSubmit={submit} className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold">Publicar aviso</h2>
          <button type="button" aria-label="Cerrar" onClick={onClose}>
            <X className="h-5 w-5" />
          </button>
        </div>
        <input className={inputCls} placeholder="Título del anuncio" required minLength={3} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
        <textarea className={`${inputCls} min-h-28`} placeholder="Descripción" required value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />
        <div className="grid gap-4 sm:grid-cols-3">
          <label className="text-sm font-medium text-slate-700">
            Curso o grupo destinatario
            <select className={`${inputCls} mt-1`} required={user.role !== "admin"} value={form.course_id} onChange={(e) => setForm({ ...form, course_id: e.target.value })}>
              {user.role === "admin" ? <option value="">Toda la institución</option> : <option value="">Selecciona un curso</option>}
              {courses.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm font-medium text-slate-700">
            Fecha del evento (opcional)
            <input type="datetime-local" className={`${inputCls} mt-1`} value={form.event_at} onChange={(e) => setForm({ ...form, event_at: e.target.value })} />
          </label>
          <label className="text-sm font-medium text-slate-700">
            Adjunto (opcional)
            <input type="file" className={`${inputCls} mt-1`} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={form.important} onChange={(e) => setForm({ ...form, important: e.target.checked })} />
          Marcar como importante
        </label>
        {error && <p className="text-sm text-rose-600">{error}</p>}
        <Button type="submit" disabled={publish.isPending}>
          {publish.isPending ? "Publicando..." : "Publicar aviso"}
        </Button>
      </form>
    </Card>
  );
}

function AnnouncementCard({ a }: { a: Announcement }) {
  const qc = useQueryClient();
  const action = useMutation({
    mutationFn: (kind: "read" | "save") => api.post(`/announcements/${a.id}/${kind}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["announcements"] }),
  });

  if (a.pinned) {
    return (
      <Card className="bg-gradient-to-br from-brand-50 to-violet-50 p-6" >
        <div className="flex flex-wrap gap-2">
          <Badge icon={<Pin className="h-3 w-3" />}>DESTACADO</Badge>
          {!a.course && <Badge tone="green" icon={<Landmark className="h-3 w-3" />}>Institucional</Badge>}
        </div>
        <h2 className="mt-3 text-2xl font-bold text-slate-900">{a.title}</h2>
        <p className="mt-2 max-w-xl text-slate-600">{a.body}</p>
        <p className="mt-3 flex items-center gap-2 text-sm text-slate-500">
          <CalendarDays className="h-4 w-4" /> {fmtDate(a.created_at)} · {a.author.full_name}
        </p>
      </Card>
    );
  }

  return (
    <Card className={`p-5 ${a.read ? "" : "ring-1 ring-brand-200"}`}>
      <div className="flex items-start gap-3" onMouseEnter={() => !a.read && action.mutate("read")}>
        <Avatar name={a.author.full_name} size="lg" />
        <div className="flex-1">
          <p className="text-sm">
            <span className="font-semibold text-slate-900">{a.author.full_name}</span>
            <span className="text-slate-500"> • {a.course?.name ?? "Institucional"}</span>
          </p>
          <p className="text-sm text-slate-400">{relative(a.created_at)}</p>
        </div>
        {a.important && (
          <Badge tone="amber" icon={<TriangleAlert className="h-3 w-3" />}>
            Importante
          </Badge>
        )}
      </div>
      <h3 className="mt-3 text-lg font-bold text-slate-900">{a.title}</h3>
      <p className="mt-1 whitespace-pre-wrap text-slate-600">{a.body}</p>
      {a.attachment && (
        <a href={fileUrl(a.attachment.id)} className="mt-3 flex items-center gap-3 rounded-xl border border-slate-200 p-3 hover:bg-slate-50">
          <FileText className="h-6 w-6 text-rose-500" />
          <span className="flex-1">
            <span className="block text-sm font-semibold">{a.attachment.filename}</span>
            <span className="text-xs text-slate-500">{fmtSize(a.attachment.size_bytes)}</span>
          </span>
          <Download className="h-5 w-5 text-slate-500" />
        </a>
      )}
      <div className="mt-4 flex justify-end border-t border-slate-100 pt-3">
        <button className={`flex items-center gap-1 text-sm ${a.saved ? "text-brand-600" : "text-slate-600"}`} onClick={() => action.mutate("save")}>
          <Bookmark className="h-4 w-4" fill={a.saved ? "currentColor" : "none"} /> {a.saved ? "Guardado" : "Guardar"}
        </button>
      </div>
    </Card>
  );
}

export default function Announcements() {
  const user = useUser();
  const [params, setParams] = useSearchParams();
  const [filter, setFilter] = useState<Filter>("todos");
  const publishing = params.get("nuevo") === "1";
  const list = useQuery({ queryKey: ["announcements", filter], queryFn: () => api.get<Announcement[]>(`/announcements?filter=${filter}`) });
  const events = useQuery({ queryKey: ["announcements", "events"], queryFn: () => api.get<Announcement[]>("/announcements/events") });

  return (
    <>
      <PageHeader
        title="Anuncios"
        subtitle="Las novedades de tu comunidad, en un solo lugar."
        action={
          isTeacher(user) && !publishing && (
            <Button onClick={() => setParams({ nuevo: "1" })}>
              <Plus className="h-4 w-4" /> Publicar aviso
            </Button>
          )
        }
      />
      {publishing && <PublishForm onClose={() => setParams({})} />}
      <div className="grid gap-6 xl:grid-cols-[1.7fr_1fr]">
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {filters.map((f) => (
              <button
                key={f.id}
                onClick={() => setFilter(f.id)}
                className={`rounded-full border px-4 py-1.5 text-sm font-medium ${filter === f.id ? "border-brand-600 bg-brand-600 text-white" : "border-slate-200 bg-white text-slate-700"}`}
              >
                {f.label}
              </button>
            ))}
          </div>
          {list.isLoading && <Spinner />}
          {list.data?.map((a) => <AnnouncementCard key={a.id} a={a} />)}
          {list.data?.length === 0 && (
            <Card>
              <Empty>No hay anuncios para mostrar.</Empty>
            </Card>
          )}
        </div>
        <div className="space-y-6">
          <Card className="p-5">
            <h2 className="flex items-center gap-2 text-lg font-bold">
              <CalendarDays className="h-5 w-5" /> Próximos eventos
            </h2>
            <ul className="mt-3 divide-y divide-slate-100">
              {events.data?.map((e) => (
                <li key={e.id} className="flex gap-4 py-3">
                  <span className="grid h-14 w-14 shrink-0 place-items-center rounded-xl bg-mint-50 text-center leading-tight text-slate-800">
                    <span>
                      <span className="block text-xl font-bold">{new Date(e.event_at!).getDate()}</span>
                      <span className="text-[11px] uppercase">{new Date(e.event_at!).toLocaleDateString("es-CO", { month: "short" }).replace(".", "")}</span>
                    </span>
                  </span>
                  <span>
                    <span className="block font-semibold">{e.title}</span>
                    <span className="flex items-center gap-1 text-sm text-slate-500">
                      <Clock className="h-3.5 w-3.5" /> {fmtDate(e.event_at!)} · {fmtTime(e.event_at!)} h
                    </span>
                  </span>
                </li>
              ))}
              {events.data?.length === 0 && <Empty>Sin eventos próximos.</Empty>}
            </ul>
          </Card>
          <Card className="p-5">
            <h2 className="flex items-center gap-2 text-lg font-bold">
              <Bell className="h-5 w-5" /> Mantente al día
            </h2>
            <p className="mt-2 text-slate-600">Recibe avisos de nuevos anuncios, recordatorios de tus cursos y eventos importantes en la campana de notificaciones.</p>
          </Card>
        </div>
      </div>
    </>
  );
}
