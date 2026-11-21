import type { ReactNode } from "react";
import { BookOpen, Calculator, Code, Database, FileText, LoaderCircle, PenLine, type LucideIcon } from "lucide-react";
import { initials } from "../lib/format";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-2xl border border-slate-200/80 bg-white shadow-card ${className}`}>{children}</section>;
}

export function CardHeader({ title, action, icon }: { title: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex items-center justify-between px-5 pt-5 pb-3">
      <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
        {icon}
        {title}
      </h2>
      {action}
    </div>
  );
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="mt-1 text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

const tones = {
  indigo: "bg-brand-50 text-brand-600",
  green: "bg-mint-50 text-mint-500",
  violet: "bg-violet-50 text-violet-500",
  sky: "bg-sky-50 text-sky-500",
  amber: "bg-amber-50 text-amber-500",
} as const;
export type Tone = keyof typeof tones;

export function StatCard({ icon: Icon, label, value, tone = "indigo" }: { icon: LucideIcon; label: string; value: ReactNode; tone?: Tone }) {
  return (
    <Card className="flex items-center gap-4 p-5">
      <div className={`grid h-14 w-14 shrink-0 place-items-center rounded-2xl ${tones[tone]}`}>
        <Icon className="h-7 w-7" strokeWidth={1.8} />
      </div>
      <div>
        <p className="text-sm text-slate-600">{label}</p>
        <p className="text-3xl font-bold text-slate-900">{value}</p>
      </div>
    </Card>
  );
}

const avatarColors = ["bg-brand-100 text-brand-700", "bg-mint-100 text-mint-700", "bg-amber-100 text-amber-700", "bg-rose-100 text-rose-700", "bg-sky-100 text-sky-700"];

export function Avatar({ name, size = "md", online }: { name: string; size?: "sm" | "md" | "lg"; online?: boolean }) {
  const s = { sm: "h-8 w-8 text-xs", md: "h-10 w-10 text-sm", lg: "h-12 w-12 text-base" }[size];
  const color = avatarColors[name.length % avatarColors.length];
  return (
    <span className={`relative inline-grid shrink-0 place-items-center rounded-full font-semibold ${s} ${color}`} aria-hidden>
      {initials(name)}
      {online && <span className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-white bg-mint-500" />}
    </span>
  );
}

const badgeTones = {
  indigo: "bg-brand-50 text-brand-600",
  green: "bg-mint-50 text-mint-700",
  amber: "bg-amber-50 text-amber-700",
  sky: "bg-sky-50 text-sky-700",
  slate: "bg-slate-100 text-slate-600",
  rose: "bg-rose-50 text-rose-700",
} as const;

export function Badge({ children, tone = "indigo", icon }: { children: ReactNode; tone?: keyof typeof badgeTones; icon?: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-lg px-2 py-0.5 text-xs font-semibold ${badgeTones[tone]}`}>
      {icon}
      {children}
    </span>
  );
}

const courseIcons: Record<string, LucideIcon> = { calc: Calculator, code: Code, pen: PenLine, db: Database, book: BookOpen };
const courseTones: Record<string, string> = {
  indigo: "from-brand-400 to-brand-600",
  green: "from-mint-400 to-mint-500",
  violet: "from-violet-300 to-violet-500",
  sky: "from-sky-300 to-sky-500",
};

export function CourseIcon({ icon, color, size = "lg" }: { icon: string; color: string; size?: "sm" | "lg" }) {
  const Icon = courseIcons[icon] ?? FileText;
  const s = size === "lg" ? "h-16 w-16 rounded-2xl" : "h-8 w-8 rounded-lg";
  return (
    <div className={`grid shrink-0 place-items-center bg-gradient-to-br text-white ${s} ${courseTones[color] ?? courseTones.indigo}`}>
      <Icon className={size === "lg" ? "h-8 w-8" : "h-4 w-4"} />
    </div>
  );
}

export function Spinner({ label = "Cargando..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 p-8 text-slate-500" role="status">
      <LoaderCircle className="h-5 w-5 animate-spin" />
      {label}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="p-6 text-center text-sm text-slate-500">{children}</p>;
}

export function Button({
  children,
  variant = "primary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "outline" | "ghost" }) {
  const styles = {
    primary: "bg-brand-600 text-white hover:bg-brand-700 disabled:bg-brand-400",
    outline: "border border-brand-600 text-brand-600 hover:bg-brand-50",
    ghost: "text-slate-600 hover:bg-slate-100",
  }[variant];
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-400 disabled:cursor-not-allowed ${styles} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export const inputCls =
  "w-full rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100";
