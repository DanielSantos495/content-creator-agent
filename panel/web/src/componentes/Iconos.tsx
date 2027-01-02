// Íconos de línea propios (24x24, trazo 1.75) para la barra lateral y acciones.
import type { ReactNode } from "react";

const Svg = ({ children, tam = 18 }: { children: ReactNode; tam?: number }) => (
  <svg width={tam} height={tam} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.75}
    strokeLinecap="round" strokeLinejoin="round" aria-hidden>{children}</svg>
);

export const IconoHoy = () => (
  <Svg><path d="M4 13.5 6.2 5.6A2 2 0 0 1 8.1 4h7.8a2 2 0 0 1 1.9 1.6L20 13.5V18a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z" /><path d="M4 13.5h4.5l1 2h5l1-2H20" /></Svg>
);
export const IconoCalendario = () => (
  <Svg><rect x="3.5" y="5" width="17" height="15" rx="2.5" /><path d="M3.5 10h17M8 3v4M16 3v4" /><path d="M8 14h2M14 14h2M8 17h2" /></Svg>
);
export const IconoResultados = () => (
  <Svg><path d="M4 20h16" /><rect x="5.5" y="11" width="3" height="6" rx="1" /><rect x="10.5" y="6" width="3" height="11" rx="1" /><rect x="15.5" y="9" width="3" height="8" rx="1" /></Svg>
);
export const IconoAgente = () => (
  <Svg><rect x="5" y="8" width="14" height="11" rx="3" /><path d="M12 8V5" /><circle cx="12" cy="4" r="1" /><circle cx="9.5" cy="13" r="1" /><circle cx="14.5" cy="13" r="1" /><path d="M10 16.2h4M3 12.5v2M21 12.5v2" /></Svg>
);
export const IconoNicho = () => (
  <Svg><path d="M5 6h9M18 6h1M5 12h3M12 12h7M5 18h11M20 18h-1" /><circle cx="16" cy="6" r="2" /><circle cx="10" cy="12" r="2" /><circle cx="18" cy="18" r="2" /></Svg>
);
export const IconoConexiones = () => (
  <Svg><path d="M9 7V3M15 7V3" /><path d="M6.5 7h11v3.5a5.5 5.5 0 0 1-11 0z" /><path d="M12 16v5" /></Svg>
);
export const IconoPanel = () => (
  <Svg><rect x="3.5" y="4.5" width="17" height="15" rx="2.5" /><path d="M9.5 4.5v15" /></Svg>
);
export const IconoSalir = () => (
  <Svg><path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4" /><path d="M10 16l-4-4 4-4M6 12h10" /></Svg>
);
export const IconoChevron = () => (
  <Svg tam={14}><path d="m8 10 4 4 4-4" /></Svg>
);
export const IconoSubir = () => <Svg tam={12}><path d="M12 19V5M6 11l6-6 6 6" /></Svg>;
export const IconoBajar = () => <Svg tam={12}><path d="M12 5v14M6 13l6 6 6-6" /></Svg>;
