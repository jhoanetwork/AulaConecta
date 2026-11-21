import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  BookOpen,
  CalendarDays,
  ChevronDown,
  CircleHelp,
  GraduationCap,
  House,
  LogOut,
  Megaphone,
  Menu,
  MessageCircle,
  Search,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import AulaBot from "./AulaBot";
import { api } from "../lib/api";
import { useAuth, useUser } from "../lib/auth";
import { relative } from "../lib/format";
import type { Conversation, Notification } from "../lib/types";
import { Avatar } from "./ui";

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <span className={`flex items-center gap-2 text-2xl font-extrabold ${light ? "text-white" : "text-slate-900"}`}>
      <GraduationCap className={`h-8 w-8 ${light ? "text-white" : "text-brand-600"}`} />
      <span>
        Aula<span className={light ? "text-white" : "text-brand-600"}>Conecta</span>
      </span>
    </span>
  );
}

function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  const convs = useQuery({
    queryKey: ["conversations"],
    queryFn: () => api.get<Conversation[]>("/conversations"),
    refetchInterval: 20_000,
  });
  const unread = convs.data?.reduce((n, c) => n + c.unread, 0) ?? 0;

  const items = [
    { to: "/", label: "Inicio", icon: House, end: true },
    { to: "/cursos", label: "Mis cursos", icon: BookOpen },
    { to: "/mensajeria", label: "Mensajería", icon: MessageCircle, badge: unread },
    { to: "/anuncios", label: "Anuncios", icon: Megaphone },
    { to: "/consultas", label: "Consultas académicas", icon: CircleHelp },
    { to: "/tutorias", label: "Tutorías", icon: CalendarDays },
    { to: "/ia", label: "Inteligencia artificial", icon: Sparkles },
  ];
  const link = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 rounded-xl px-4 py-3 text-[15px] font-medium transition ${
      isActive ? "bg-brand-50 text-brand-600" : "text-slate-700 hover:bg-slate-100"
    }`;

  return (
    <nav className="flex h-full flex-col" aria-label="Principal">
      <div className="px-6 py-6">
        <Logo />
      </div>
      <ul className="flex-1 space-y-1 px-3">
        {items.map(({ to, label, icon: Icon, end, badge }) => (
          <li key={to}>
            <NavLink to={to} end={end} className={link} onClick={onNavigate}>
              <Icon className="h-5 w-5" />
              <span className="flex-1">{label}</span>
              {!!badge && (
                <span className="grid h-6 min-w-6 place-items-center rounded-full bg-brand-600 px-1.5 text-xs font-bold text-white">
                  {badge}
                </span>
              )}
            </NavLink>
          </li>
        ))}
      </ul>
      <ul className="space-y-1 border-t border-slate-100 px-3 py-4">
        <li>
          <NavLink to="/ayuda" className={link} onClick={onNavigate}>
            <CircleHelp className="h-5 w-5" /> Ayuda
          </NavLink>
        </li>
        <li>
          <NavLink to="/configuracion" className={link} onClick={onNavigate}>
            <Settings className="h-5 w-5" /> Configuración
          </NavLink>
        </li>
      </ul>
    </nav>
  );
}

function useClickOutside(onOutside: () => void) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onOutside();
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [onOutside]);
  return ref;
}

function NotificationsMenu() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const ref = useClickOutside(() => setOpen(false));
  const count = useQuery({
    queryKey: ["notifications", "count"],
    queryFn: () => api.get<{ count: number }>("/notifications/unread-count"),
    refetchInterval: 20_000,
  });
  const list = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.get<Notification[]>("/notifications"),
    enabled: open,
  });
  const readAll = useMutation({
    mutationFn: () => api.post("/notifications/read-all"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  return (
    <div className="relative" ref={ref}>
      <button
        className="relative grid h-10 w-10 place-items-center rounded-full text-slate-600 hover:bg-slate-100"
        aria-label="Notificaciones"
        onClick={() => setOpen((v) => !v)}
      >
        <Bell className="h-6 w-6" />
        {!!count.data?.count && <span className="absolute right-2 top-2 h-2.5 w-2.5 rounded-full bg-brand-600 ring-2 ring-white" />}
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-80 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl">
          <div className="flex items-center justify-between px-3 py-2">
            <p className="font-semibold">Notificaciones</p>
            <button className="text-xs font-semibold text-brand-600" onClick={() => readAll.mutate()}>
              Marcar todo como leído
            </button>
          </div>
          <ul className="max-h-96 overflow-y-auto">
            {list.data?.length === 0 && <li className="p-4 text-sm text-slate-500">No tienes notificaciones.</li>}
            {list.data?.map((n) => (
              <li key={n.id}>
                <button
                  className="flex w-full gap-3 rounded-xl px-3 py-2 text-left hover:bg-slate-50"
                  onClick={() => {
                    setOpen(false);
                    navigate(n.link);
                  }}
                >
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${n.read_at ? "bg-slate-200" : "bg-brand-600"}`} />
                  <span>
                    <span className="block text-sm text-slate-800">{n.title}</span>
                    <span className="text-xs text-slate-400">{relative(n.created_at)}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function UserMenu() {
  const user = useUser();
  const { logout } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useClickOutside(() => setOpen(false));
  return (
    <div className="relative" ref={ref}>
      <button className="flex items-center gap-3 rounded-xl px-2 py-1 hover:bg-slate-50" onClick={() => setOpen((v) => !v)}>
        <Avatar name={user.full_name} size="lg" />
        <span className="hidden text-left sm:block">
          <span className="block font-semibold text-slate-900">{user.full_name}</span>
          <span className="block text-sm capitalize text-slate-500">{user.role}</span>
        </span>
        <ChevronDown className="h-5 w-5 text-slate-500" />
      </button>
      {open && (
        <div className="absolute right-0 z-30 mt-2 w-56 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl">
          <p className="truncate px-3 py-2 text-xs text-slate-500">{user.email}</p>
          <button className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-rose-600 hover:bg-rose-50" onClick={() => logout()}>
            <LogOut className="h-4 w-4" /> Cerrar sesión
          </button>
        </div>
      )}
    </div>
  );
}

export default function Layout() {
  const [mobileNav, setMobileNav] = useState(false);
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 border-r border-slate-200 bg-white lg:block">
        <SideNav />
      </aside>
      {mobileNav && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setMobileNav(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-white">
            <button className="absolute right-3 top-6 p-2" aria-label="Cerrar menú" onClick={() => setMobileNav(false)}>
              <X className="h-5 w-5" />
            </button>
            <SideNav onNavigate={() => setMobileNav(false)} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center gap-4 border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur sm:px-6">
          <button className="rounded-lg p-2 lg:hidden" aria-label="Abrir menú" onClick={() => setMobileNav(true)}>
            <Menu className="h-6 w-6" />
          </button>
          <label className="relative hidden max-w-xl flex-1 md:block">
            <span className="sr-only">Buscar</span>
            <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
            <input className="w-full rounded-xl border border-slate-200 py-2.5 pl-12 pr-4 text-sm focus:border-brand-400 focus:outline-none" placeholder="Buscar en AulaConecta" />
          </label>
          <div className="ml-auto flex items-center gap-4">
            <NotificationsMenu />
            <span className="h-8 w-px bg-slate-200" />
            <UserMenu />
          </div>
        </header>
        <main className="flex-1 px-4 py-6 pb-24 sm:px-8">
          <Outlet />
        </main>
        <AulaBot />
      </div>
    </div>
  );
}
