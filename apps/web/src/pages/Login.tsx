import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { BarChart3, BookOpen, CalendarDays, ClipboardCheck, Code, Eye, EyeOff, FlaskConical, GraduationCap, Lock, Mail, MessageCircle, UsersRound } from "lucide-react";
import { Logo } from "../components/Layout";
import { Button } from "../components/ui";
import { useAuth } from "../lib/auth";
import type { Role } from "../lib/types";

const orbit = [
  { label: "Literatura Contemporánea", pct: 75, icon: BookOpen, pos: "left-[28%] top-0" },
  { label: "Programación I", pct: 90, icon: Code, pos: "right-0 top-[42%]" },
  { label: "Estadística Aplicada", pct: 80, icon: BarChart3, pos: "left-[30%] bottom-0" },
  { label: "Química General", pct: 60, icon: FlaskConical, pos: "left-0 top-[42%]" },
];

function Illustration() {
  return (
    <div className="relative mx-auto mt-10 hidden h-80 w-full max-w-md lg:block" aria-hidden>
      <div className="absolute inset-10 rounded-full border-2 border-dashed border-white/40" />
      <div className="absolute left-1/2 top-1/2 grid h-28 w-40 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-xl bg-white/90 shadow-xl">
        <GraduationCap className="h-12 w-12 text-brand-600" />
      </div>
      {orbit.map(({ label, pct, icon: Icon, pos }) => (
        <div key={label} className={`absolute ${pos} w-40 rounded-xl bg-white p-3 shadow-lg`}>
          <div className="flex items-center gap-2">
            <span className="grid h-8 w-8 place-items-center rounded-lg bg-brand-50 text-brand-600">
              <Icon className="h-4 w-4" />
            </span>
            <span className="text-xs font-semibold leading-tight text-slate-800">{label}</span>
          </div>
          <div className="mt-2 flex items-center gap-2">
            <div className="h-1.5 flex-1 rounded-full bg-slate-100">
              <div className="h-1.5 rounded-full bg-mint-400" style={{ width: `${pct}%` }} />
            </div>
            <span className="text-[10px] text-slate-500">{pct}%</span>
          </div>
        </div>
      ))}
      {[UsersRound, MessageCircle, CalendarDays, ClipboardCheck].map((Icon, i) => (
        <span
          key={i}
          className={`absolute grid h-11 w-11 place-items-center rounded-xl bg-white/90 text-brand-600 shadow ${
            ["left-2 top-6", "right-6 top-8", "left-4 bottom-6", "right-8 bottom-8"][i]
          }`}
        >
          <Icon className="h-5 w-5" />
        </span>
      ))}
    </div>
  );
}

export default function Login() {
  const { user, login } = useAuth();
  const [role, setRole] = useState<Role>("estudiante");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [show, setShow] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(email, password, role);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar sesión");
    } finally {
      setBusy(false);
    }
  }

  const tab = (r: Role, label: string, Icon: typeof GraduationCap) => (
    <button
      type="button"
      role="tab"
      aria-selected={role === r}
      onClick={() => setRole(r)}
      className={`flex flex-1 items-center justify-center gap-2 rounded-xl py-3 font-semibold transition ${
        role === r ? "bg-brand-600 text-white shadow" : "text-slate-700 hover:bg-slate-50"
      }`}
    >
      <Icon className="h-5 w-5" /> {label}
    </button>
  );

  return (
    <div className="grid min-h-screen lg:grid-cols-[45%_55%]">
      <section className="relative overflow-hidden bg-brand-600 px-8 py-10 text-white sm:px-14">
        <div className="absolute -right-24 -top-24 h-72 w-72 rounded-full bg-white/10" />
        <div className="absolute -bottom-32 -left-16 h-80 w-80 rounded-full bg-white/10" />
        <div className="relative">
          <span className="inline-flex rounded-2xl bg-white p-2">
            <GraduationCap className="h-8 w-8 text-brand-600" />
          </span>
          <span className="ml-3 align-middle text-3xl font-extrabold">AulaConecta</span>
          <h1 className="mt-10 text-4xl font-extrabold leading-tight sm:text-5xl">
            Tu comunidad académica, más <span className="underline decoration-mint-400 decoration-4 underline-offset-8">cerca</span>.
          </h1>
          <p className="mt-4 text-lg text-white/85">Aprende, comparte y conecta en un solo lugar.</p>
          <Illustration />
        </div>
      </section>

      <section className="flex items-center justify-center bg-white px-6 py-12">
        <form onSubmit={submit} className="w-full max-w-lg" noValidate>
          <div className="mb-8 lg:hidden">
            <Logo />
          </div>
          <h2 className="text-4xl font-extrabold text-slate-900">Bienvenido de nuevo</h2>
          <p className="mt-2 text-lg text-slate-500">Ingresa para continuar tu aprendizaje</p>

          <div role="tablist" aria-label="Perfil" className="mt-8 flex rounded-2xl border border-slate-200 p-1">
            {tab("estudiante", "Estudiante", GraduationCap)}
            {tab("docente", "Docente", UsersRound)}
          </div>

          <label className="mt-6 block font-semibold text-slate-800" htmlFor="email">
            Correo institucional
          </label>
          <div className="relative mt-2">
            <Mail className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
            <input
              id="email"
              type="email"
              autoComplete="username"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="nombre@universidad.edu"
              className="w-full rounded-xl border border-slate-200 py-3.5 pl-12 pr-4 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
            />
          </div>

          <label className="mt-5 block font-semibold text-slate-800" htmlFor="password">
            Contraseña
          </label>
          <div className="relative mt-2">
            <Lock className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
            <input
              id="password"
              type={show ? "text" : "password"}
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-200 py-3.5 pl-12 pr-12 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
            />
            <button
              type="button"
              aria-label={show ? "Ocultar contraseña" : "Mostrar contraseña"}
              onClick={() => setShow((v) => !v)}
              className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-slate-500"
            >
              {show ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
            </button>
          </div>

          <div className="mt-4 flex items-center justify-between text-sm">
            <label className="flex items-center gap-2 text-slate-700">
              <input type="checkbox" defaultChecked className="h-4 w-4 accent-brand-600" /> Recordar mi sesión
            </label>
            <span className="text-brand-600" title="Contacta a soporte para restablecerla">
              ¿Olvidaste tu contraseña?
            </span>
          </div>

          {error && (
            <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">
              {error}
            </p>
          )}

          <Button type="submit" className="mt-6 w-full py-3.5 text-lg" disabled={busy || !email || !password}>
            {busy ? "Ingresando..." : "Iniciar sesión"}
          </Button>

          <p className="mt-8 text-center text-slate-600">
            ¿Necesitas ayuda? <span className="font-semibold text-brand-600">Contactar soporte</span>
          </p>
          <p className="mt-6 text-center text-xs text-slate-400">© 2026 AulaConecta</p>
        </form>
      </section>
    </div>
  );
}
