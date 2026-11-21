const TZ = "America/Bogota";

export const fmtTime = (iso: string) =>
  new Date(iso).toLocaleTimeString("es-CO", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: TZ });

export const fmtDate = (iso: string, opts: Intl.DateTimeFormatOptions = {}) =>
  new Date(iso).toLocaleDateString("es-CO", { weekday: "short", day: "numeric", month: "long", timeZone: TZ, ...opts });

export const fmtLongToday = () => {
  const s = new Date().toLocaleDateString("es-CO", { weekday: "long", day: "numeric", month: "long", timeZone: TZ });
  return s.charAt(0).toUpperCase() + s.slice(1);
};

export function relative(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "Ahora";
  if (diff < 3600) return `Hace ${Math.floor(diff / 60)} min`;
  if (diff < 86400) return `Hace ${Math.floor(diff / 3600)} h`;
  if (diff < 172800) return "Ayer";
  return new Date(iso).toLocaleDateString("es-CO", { day: "numeric", month: "short", timeZone: TZ });
}

export const isToday = (iso: string) =>
  new Date(iso).toLocaleDateString("es-CO", { timeZone: TZ }) ===
  new Date().toLocaleDateString("es-CO", { timeZone: TZ });

export const fmtSize = (bytes: number) =>
  bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB` : `${Math.ceil(bytes / 1024)} KB`;

export const initials = (name: string) =>
  name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");

export const firstName = (name: string) => name.split(" ")[0];
