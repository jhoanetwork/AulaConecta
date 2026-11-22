import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Bot, ChevronRight, SendHorizontal, Sparkles, ThumbsDown, ThumbsUp, X } from "lucide-react";
import { api } from "../lib/api";
import { firstName } from "../lib/format";
import { useUser } from "../lib/auth";
import type { ChatResponse } from "../lib/types";

interface Turn {
  from: "user" | "bot";
  text: string;
  data?: ChatResponse;
  rated?: boolean;
}

const INTENT_LABEL: Record<string, string> = {
  saludo: "Saludo",
  ayuda: "Ayuda",
  entregas: "Entregas",
  tutorias: "Tutorías",
  anuncios: "Anuncios",
  mensajes: "Mensajes",
  progreso: "Progreso",
  duda_academica: "Duda académica",
  despedida: "Despedida",
  docentes: "Docentes",
  horario: "Agenda",
  estudio: "Estudio",
  sobre_bot: "Sobre AulaBot",
  crear_consulta: "Crear consulta",
  mis_consultas: "Mis consultas",
};

export default function AulaBot() {
  const user = useUser();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([
    {
      from: "bot",
      text: `¡Hola, ${firstName(user.full_name)}! Soy AulaBot 🤖. Pregúntame por tus entregas, tutorías, anuncios o escribe tu duda y busco si ya fue respondida.`,
      data: {
        intent: "saludo",
        confidence: 1,
        keywords: [],
        reply: "",
        items: [],
        suggestions: ["¿Qué tengo para esta semana?", "¿Quiénes son mis profesores?", "¿Cómo voy en mis cursos?", "Explícame la regla de la cadena"],
      },
    },
  ]);
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, open]);

  async function ask(message: string) {
    if (!message.trim() || busy) return;
    setTurns((t) => [...t, { from: "user", text: message }]);
    setText("");
    setBusy(true);
    try {
      const previous = [...turns].reverse().find((t) => t.from === "bot" && t.data)?.data?.intent;
      const data = await api.post<ChatResponse>("/ai/chat", { message, context_intent: previous });
      setTurns((t) => [...t, { from: "bot", text: data.reply, data }]);
    } catch {
      setTurns((t) => [...t, { from: "bot", text: "Tuve un problema para responder. Intenta de nuevo en un momento." }]);
    } finally {
      setBusy(false);
    }
  }

  function rate(index: number, useful: boolean) {
    const turn = turns[index];
    api.post("/ai/feedback", { kind: useful ? "respuesta_util" : "respuesta_no_util", label: turn.data?.intent }).catch(() => undefined);
    setTurns((t) => t.map((x, i) => (i === index ? { ...x, rated: true } : x)));
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    ask(text);
  }

  const last = [...turns].reverse().find((t) => t.from === "bot" && t.data?.suggestions.length);

  return (
    <>
      {!open && (
        <button
          onClick={() => setOpen(true)}
          aria-label="Abrir AulaBot"
          className="fixed bottom-6 right-6 z-40 flex items-center gap-2 rounded-full bg-brand-600 px-5 py-3.5 font-semibold text-white shadow-xl shadow-brand-600/30 transition hover:bg-brand-700"
        >
          <Bot className="h-6 w-6" /> AulaBot
          <span className="rounded-full bg-white/20 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide">IA</span>
        </button>
      )}
      {open && (
        <section
          aria-label="AulaBot"
          className="fixed inset-x-3 bottom-3 z-40 flex h-[75vh] flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl sm:inset-x-auto sm:right-6 sm:w-[400px]"
        >
          <header className="flex items-center gap-3 bg-gradient-to-r from-brand-600 to-violet-500 px-4 py-3 text-white">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-white/20">
              <Bot className="h-6 w-6" />
            </span>
            <div className="flex-1">
              <p className="font-bold">AulaBot</p>
              <p className="flex items-center gap-1 text-xs text-white/80">
                <Sparkles className="h-3 w-3" /> Asistente con IA · procesa tu texto dentro de AulaConecta
              </p>
            </div>
            <button aria-label="Cerrar AulaBot" onClick={() => setOpen(false)} className="rounded-full p-1 hover:bg-white/20">
              <X className="h-5 w-5" />
            </button>
          </header>

          <div className="flex-1 space-y-3 overflow-y-auto bg-slate-50 p-4">
            {turns.map((t, i) => (
              <div key={i} className={t.from === "user" ? "flex justify-end" : ""}>
                {t.from === "user" ? (
                  <p className="max-w-[85%] rounded-2xl rounded-br-md bg-brand-600 px-4 py-2 text-sm text-white">{t.text}</p>
                ) : (
                  <div className="max-w-[92%] space-y-2">
                    <p className="whitespace-pre-wrap rounded-2xl rounded-bl-md bg-white px-4 py-2.5 text-sm text-slate-800 shadow-card">{t.text}</p>
                    {t.data?.generated_by && (
                      <p className="flex items-center gap-1 text-[11px] text-violet-600">
                        <Sparkles className="h-3 w-3" /> Explicación generada por IA ({t.data.generated_by}) con información de la plataforma. Verifícala con tu docente.
                      </p>
                    )}
                    {!!(t.data?.entities && (t.data.entities.cursos.length || t.data.entities.docentes.length || t.data.entities.periodo)) && (
                      <div className="flex flex-wrap gap-1">
                        {[...t.data.entities.cursos, ...t.data.entities.docentes, ...(t.data.entities.periodo ? [t.data.entities.periodo] : [])].map((e) => (
                          <span key={e} className="rounded-full bg-mint-50 px-2 py-0.5 text-[10px] font-semibold text-mint-700">
                            {e}
                          </span>
                        ))}
                      </div>
                    )}
                    {!!t.data?.items.length && (
                      <ul className="space-y-1.5">
                        {t.data.items.map((it, j) => (
                          <li key={j}>
                            <Link
                              to={it.link}
                              onClick={() => setOpen(false)}
                              className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm hover:border-brand-400"
                            >
                              <span className="flex-1">
                                <span className="block font-semibold text-slate-800">{it.title}</span>
                                <span className="text-xs text-slate-500">{it.subtitle}</span>
                              </span>
                              <ChevronRight className="h-4 w-4 text-slate-400" />
                            </Link>
                          </li>
                        ))}
                      </ul>
                    )}
                    {i > 0 && t.data && (
                      <div className="flex items-center gap-2 text-[11px] text-slate-400">
                        <span className="rounded bg-brand-50 px-1.5 py-0.5 font-semibold text-brand-600">
                          {INTENT_LABEL[t.data.intent] ?? t.data.intent} · {Math.round(t.data.confidence * 100)}%
                        </span>
                        {t.rated ? (
                          <span>¡Gracias por tu opinión!</span>
                        ) : (
                          <>
                            <span>¿Te sirvió?</span>
                            <button aria-label="Respuesta útil" onClick={() => rate(i, true)} className="hover:text-mint-500">
                              <ThumbsUp className="h-3.5 w-3.5" />
                            </button>
                            <button aria-label="Respuesta no útil" onClick={() => rate(i, false)} className="hover:text-rose-500">
                              <ThumbsDown className="h-3.5 w-3.5" />
                            </button>
                          </>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
            {busy && <p className="text-sm text-slate-400">AulaBot está pensando…</p>}
            <div ref={bottom} />
          </div>

          {last && (
            <div className="flex gap-2 overflow-x-auto border-t border-slate-100 px-3 py-2">
              {last.data!.suggestions.map((s) => (
                <button key={s} onClick={() => ask(s)} className="shrink-0 rounded-full border border-brand-200 px-3 py-1 text-xs font-medium text-brand-600 hover:bg-brand-50">
                  {s}
                </button>
              ))}
            </div>
          )}
          <form onSubmit={submit} className="flex gap-2 border-t border-slate-100 p-3">
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              maxLength={1000}
              placeholder="Escribe tu pregunta…"
              aria-label="Mensaje para AulaBot"
              className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm focus:border-brand-400 focus:outline-none"
            />
            <button type="submit" disabled={!text.trim() || busy} aria-label="Enviar" className="grid h-10 w-10 place-items-center rounded-xl bg-brand-600 text-white disabled:bg-brand-400">
              <SendHorizontal className="h-4 w-4" />
            </button>
          </form>
          <p className="bg-white px-3 pb-2 text-center text-[10px] text-slate-400">
            Las respuestas de la IA pueden equivocarse. Confirma lo importante con tu docente.
          </p>
        </section>
      )}
    </>
  );
}
