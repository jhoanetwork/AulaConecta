import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCheck, Download, Paperclip, Plus, Search, Send, UsersRound, X } from "lucide-react";
import { Avatar, Button, Card, Empty, PageHeader, Spinner, inputCls } from "../components/ui";
import { api, fileUrl } from "../lib/api";
import { useUser } from "../lib/auth";
import { fmtDate, fmtSize, fmtTime, isToday, relative } from "../lib/format";
import type { Attachment, Conversation, Message, UserBrief } from "../lib/types";

function NewConversation({ onCreated, onClose }: { onCreated: (id: number) => void; onClose: () => void }) {
  const contacts = useQuery({ queryKey: ["contacts"], queryFn: () => api.get<UserBrief[]>("/contacts") });
  const create = useMutation({
    mutationFn: (user_id: number) => api.post<Conversation>("/conversations", { user_id }),
    onSuccess: (c) => onCreated(c.id),
  });
  return (
    <div className="absolute inset-0 z-10 flex flex-col bg-white">
      <div className="flex items-center justify-between border-b p-4">
        <p className="font-semibold">Nueva conversación</p>
        <button aria-label="Cerrar" onClick={onClose}>
          <X className="h-5 w-5" />
        </button>
      </div>
      <ul className="flex-1 overflow-y-auto p-2">
        {contacts.data?.map((c) => (
          <li key={c.id}>
            <button className="flex w-full items-center gap-3 rounded-xl p-3 text-left hover:bg-slate-50" onClick={() => create.mutate(c.id)}>
              <Avatar name={c.full_name} />
              <span>
                <span className="block font-semibold">{c.full_name}</span>
                <span className="text-sm capitalize text-slate-500">{c.role}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ConversationList({ selected, onSelect }: { selected?: number; onSelect: (id: number) => void }) {
  const [filter, setFilter] = useState<"todos" | "no_leidos">("todos");
  const [q, setQ] = useState("");
  const [creating, setCreating] = useState(false);
  const convs = useQuery({ queryKey: ["conversations"], queryFn: () => api.get<Conversation[]>("/conversations"), refetchInterval: 10_000 });
  const list = (convs.data ?? [])
    .filter((c) => filter === "todos" || c.unread > 0)
    .filter((c) => c.title.toLowerCase().includes(q.toLowerCase()));

  return (
    <div className="relative flex h-full flex-col border-r border-slate-100">
      <div className="space-y-3 p-4">
        <div className="flex gap-2">
          <label className="relative flex-1">
            <span className="sr-only">Buscar conversación</span>
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input className={`${inputCls} pl-9`} placeholder="Buscar conversación" value={q} onChange={(e) => setQ(e.target.value)} />
          </label>
          <Button variant="outline" className="px-3" aria-label="Nueva conversación" onClick={() => setCreating(true)}>
            <Plus className="h-4 w-4" />
          </Button>
        </div>
        <div className="grid grid-cols-2 rounded-xl border border-slate-200 p-1 text-sm">
          {(["todos", "no_leidos"] as const).map((f) => (
            <button key={f} onClick={() => setFilter(f)} className={`rounded-lg py-2 font-semibold ${filter === f ? "bg-brand-600 text-white" : "text-slate-600"}`}>
              {f === "todos" ? "Todos" : "No leídos"}
            </button>
          ))}
        </div>
      </div>
      <ul className="flex-1 overflow-y-auto px-2 pb-2">
        {convs.isLoading && <Spinner />}
        {list.map((c) => (
          <li key={c.id}>
            <button
              onClick={() => onSelect(c.id)}
              className={`flex w-full gap-3 rounded-xl p-3 text-left ${selected === c.id ? "bg-brand-50" : "hover:bg-slate-50"}`}
            >
              {c.is_group ? (
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-50 text-brand-600">
                  <UsersRound className="h-5 w-5" />
                </span>
              ) : (
                <Avatar name={c.title} />
              )}
              <span className="min-w-0 flex-1">
                <span className="flex justify-between gap-2">
                  <span className="truncate font-semibold text-slate-900">{c.title}</span>
                  {c.last_message_at && <span className="shrink-0 text-xs text-slate-400">{isToday(c.last_message_at) ? fmtTime(c.last_message_at) : relative(c.last_message_at)}</span>}
                </span>
                <span className="flex justify-between gap-2">
                  <span className="truncate text-sm text-slate-500">{c.last_message ?? "Sin mensajes"}</span>
                  {c.unread > 0 && <span className="grid h-5 min-w-5 place-items-center rounded-full bg-brand-600 px-1 text-[11px] font-bold text-white">{c.unread}</span>}
                </span>
              </span>
            </button>
          </li>
        ))}
        {!convs.isLoading && list.length === 0 && <Empty>No hay conversaciones.</Empty>}
      </ul>
      {creating && (
        <NewConversation
          onClose={() => setCreating(false)}
          onCreated={(id) => {
            setCreating(false);
            onSelect(id);
          }}
        />
      )}
    </div>
  );
}

function AttachmentChip({ att, mine }: { att: Attachment; mine: boolean }) {
  return (
    <a
      href={fileUrl(att.id)}
      className={`flex items-center gap-3 rounded-xl p-3 ${mine ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800"}`}
    >
      <span className="grid h-10 w-10 place-items-center rounded-lg bg-white text-xs font-bold text-rose-500">{att.filename.split(".").pop()?.toUpperCase()}</span>
      <span className="flex-1">
        <span className="block font-semibold">{att.filename}</span>
        <span className="text-xs opacity-80">{fmtSize(att.size_bytes)}</span>
      </span>
      <Download className="h-5 w-5" />
    </a>
  );
}

function Thread({ conversation }: { conversation: Conversation }) {
  const me = useUser();
  const qc = useQueryClient();
  const [body, setBody] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const msgs = useQuery({
    queryKey: ["messages", conversation.id],
    queryFn: () => api.get<Message[]>(`/conversations/${conversation.id}/messages`),
    refetchInterval: 5_000,
  });
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
    qc.invalidateQueries({ queryKey: ["conversations"] });
  }, [msgs.data?.length, qc]);

  const send = useMutation({
    mutationFn: async () => {
      const attachment_id = file ? (await api.upload<Attachment>(file)).id : undefined;
      return api.post<Message>(`/conversations/${conversation.id}/messages`, { body, attachment_id });
    },
    onSuccess: () => {
      setBody("");
      setFile(null);
      setError(null);
      qc.invalidateQueries({ queryKey: ["messages", conversation.id] });
    },
    onError: (e) => setError(e.message),
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    if (body.trim() || file) send.mutate();
  }

  let lastDay = "";
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-slate-100 p-4">
        {conversation.is_group ? (
          <span className="grid h-12 w-12 place-items-center rounded-full bg-brand-50 text-brand-600">
            <UsersRound className="h-6 w-6" />
          </span>
        ) : (
          <Avatar name={conversation.title} size="lg" online />
        )}
        <div>
          <p className="text-lg font-bold">{conversation.title}</p>
          <p className="text-sm text-slate-500">{conversation.is_group ? "Grupo del curso" : conversation.subtitle}</p>
        </div>
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto p-5">
        {msgs.isLoading && <Spinner />}
        {msgs.data?.map((m) => {
          const mine = m.sender.id === me.id;
          const day = fmtDate(m.created_at);
          const showDay = day !== lastDay;
          lastDay = day;
          return (
            <div key={m.id}>
              {showDay && (
                <p className="my-3 text-center">
                  <span className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-600">{isToday(m.created_at) ? `Hoy, ${day}` : day}</span>
                </p>
              )}
              <div className={`flex gap-3 ${mine ? "justify-end" : ""}`}>
                {!mine && <Avatar name={m.sender.full_name} size="sm" />}
                <div className={`max-w-[75%] space-y-1 ${mine ? "items-end text-right" : ""}`}>
                  {conversation.is_group && !mine && <p className="text-xs font-semibold text-slate-500">{m.sender.full_name}</p>}
                  {m.body && (
                    <p className={`inline-block whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-left ${mine ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800"}`}>
                      {m.body}
                    </p>
                  )}
                  {m.attachment && <AttachmentChip att={m.attachment} mine={mine} />}
                  <p className="flex items-center justify-end gap-1 text-xs text-slate-400">
                    {fmtTime(m.created_at)} {mine && <CheckCheck className="h-4 w-4 text-brand-600" />}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
        <div ref={bottom} />
      </div>
      <form onSubmit={submit} className="border-t border-slate-100 p-4">
        {file && (
          <p className="mb-2 flex items-center gap-2 text-sm text-slate-600">
            <Paperclip className="h-4 w-4" /> {file.name}
            <button type="button" aria-label="Quitar adjunto" onClick={() => setFile(null)}>
              <X className="h-4 w-4" />
            </button>
          </p>
        )}
        {error && <p className="mb-2 text-sm text-rose-600">{error}</p>}
        <div className="flex gap-2">
          <label className="grid h-11 w-11 cursor-pointer place-items-center rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-50">
            <Paperclip className="h-5 w-5" />
            <span className="sr-only">Adjuntar archivo</span>
            <input type="file" className="hidden" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
          <input className={inputCls} placeholder="Escribe un mensaje..." value={body} onChange={(e) => setBody(e.target.value)} maxLength={4000} />
          <Button type="submit" disabled={send.isPending || (!body.trim() && !file)} className="px-6">
            <Send className="h-4 w-4" /> Enviar
          </Button>
        </div>
      </form>
    </div>
  );
}

export default function Messages() {
  const [params, setParams] = useSearchParams();
  const selectedId = Number(params.get("c")) || undefined;
  const convs = useQuery({ queryKey: ["conversations"], queryFn: () => api.get<Conversation[]>("/conversations") });
  const selected = useMemo(
    () => convs.data?.find((c) => c.id === selectedId) ?? (selectedId ? undefined : convs.data?.[0]),
    [convs.data, selectedId],
  );

  return (
    <>
      <PageHeader title="Mensajería" subtitle="Conversa con tu comunidad académica." />
      <Card className="grid h-[calc(100vh-14rem)] min-h-[520px] overflow-hidden md:grid-cols-[320px_1fr]">
        <div className={selected ? "hidden md:block" : ""}>
          <ConversationList selected={selected?.id} onSelect={(id) => setParams({ c: String(id) })} />
        </div>
        <div className={selected ? "" : "hidden md:block"}>
          {selected ? <Thread key={selected.id} conversation={selected} /> : <Empty>Selecciona una conversación.</Empty>}
        </div>
      </Card>
    </>
  );
}
