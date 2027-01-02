import { createContext, useCallback, useEffect, useState } from "react";

/** true cuando el panel corre en la nube: no hay archivos ni terminal a mano. */
export const EnLaNube = createContext(false);

// La cuenta y el dueño están en Colombia (UTC-5 todo el año, sin horario de verano).
export const ZONA = "America/Bogota";
export const OFFSET = "-05:00";

const fmt = (o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("es-CO", { timeZone: ZONA, ...o });
const fDia = fmt({ weekday: "long", day: "numeric", month: "long" });
const fCorta = fmt({ weekday: "short", day: "numeric", month: "short" });
const fHora = fmt({ hour: "numeric", minute: "2-digit", hour12: false });
const fNum = new Intl.NumberFormat("es-CO");

export const fecha = (iso: string | Date) => fDia.format(new Date(iso));
export const fechaCorta = (iso: string | Date) => fCorta.format(new Date(iso)).replace(/\./g, "");
const fDiaMes = fmt({ day: "numeric", month: "short" });
export const diaMes = (d: string | Date | number) =>
  fDiaMes.format(typeof d === "string" && d.length === 10 ? new Date(`${d}T12:00:00${OFFSET}`) : new Date(d)).replace(/\./g, "").replace(" de ", " ");
export const hora = (iso: string | Date) => fHora.format(new Date(iso));
export const num = (n: number | null | undefined) => (n == null ? "–" : fNum.format(Math.round(n)));
const decimal = (x: number) => x.toLocaleString("es-CO", { maximumFractionDigits: x < 10 ? 1 : 0 });
export const compacto = (n: number | null | undefined) =>
  n == null ? "–" : Math.abs(n) < 1000 ? fNum.format(Math.round(n)) : Math.abs(n) < 1e6 ? `${decimal(n / 1000)} mil` : `${decimal(n / 1e6)} M`;
export const pct = (x: number | null | undefined, decimales = 1) =>
  x == null ? "–" : `${(x * 100).toLocaleString("es-CO", { maximumFractionDigits: decimales, minimumFractionDigits: decimales })} %`;

/** Clave AAAA-MM-DD del día en Colombia. */
export const claveDia = (d: string | Date) => {
  const partes = fmt({ year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date(d));
  const v = (t: string) => partes.find((p) => p.type === t)!.value;
  return `${v("year")}-${v("month")}-${v("day")}`;
};

/** Valor para <input type="datetime-local"> en hora de Colombia. */
export const aInputLocal = (iso: string | Date) => {
  const d = new Date(new Date(iso).getTime() - 5 * 3600_000);
  return d.toISOString().slice(0, 16);
};
export const desdeInputLocal = (valor: string) => (valor ? `${valor}:00${OFFSET}` : null);

/** Próxima franja libre a las 18:00 de Colombia (la hora del cron de publicación). */
export const siguiente18 = (ocupados: (string | null)[] = []) => {
  const tomados = new Set(ocupados.filter(Boolean).map((o) => claveDia(o!)));
  const ahora = new Date();
  for (let i = 0; i < 60; i++) {
    const dia = claveDia(new Date(ahora.getTime() + i * 86400_000));
    const candidato = new Date(`${dia}T18:00:00${OFFSET}`);
    if (candidato > ahora && !tomados.has(dia)) return candidato;
  }
  return new Date(ahora.getTime() + 86400_000);
};

export const nombresEstado: Record<string, string> = {
  idea: "Idea",
  revisado: "Por aprobar",
  aprobado: "Programado",
  publicando: "Publicando",
  publicado: "Publicado",
  descartado: "Descartado",
  error: "Con error",
  revisar_manual: "Revisar a mano",
};

export const nombreFormato = (f: string) => (f === "post_unico" ? "Imagen" : "Carrusel");

export function useDatos<T>(cargar: () => Promise<T>, deps: unknown[] = []) {
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const recargar = useCallback(() => {
    setError(null);
    return cargar().then(setDatos).catch((e: Error) => setError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => {
    recargar();
  }, [recargar]);
  return { datos, error, recargar };
}

export function useRuta(): [string[], (r: string) => void] {
  const leer = () => (window.location.hash.replace(/^#\/?/, "") || "hoy").split("/");
  const [ruta, setRuta] = useState(leer);
  useEffect(() => {
    const alCambiar = () => {
      setRuta(leer());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", alCambiar);
    return () => window.removeEventListener("hashchange", alCambiar);
  }, []);
  return [ruta, (r: string) => (window.location.hash = `/${r}`)];
}
