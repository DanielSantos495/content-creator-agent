// Cliente de la API del panel (panel/api.py). Los tipos siguen las respuestas de panel/datos.py.

export type Estado =
  | "idea" | "revisado" | "aprobado" | "publicando" | "publicado" | "descartado" | "error" | "revisar_manual";

export interface Diseno { paleta: string; papel: string; composicion: string }

export interface PostResumen {
  id: number;
  estado: Estado;
  tema: string;
  formato: "carrusel" | "post_unico";
  pilar: string | null;
  gancho: string | null;
  voz: "base" | "peludo";
  tipo_gancho?: string | null;
  slides: number;
  titulo: string | null;
  caption: string | null;
  diseno: Diseno | null;
  nota_revisor: number | null;
  programado_para: string | null;
  publicado: string | null;
  permalink: string | null;
  editado: boolean;
  motivo_rechazo: string | null;
  error: string | null;
  creado: string;
  actualizado: string;
}

export interface Metricas {
  horas?: number;
  alcance?: number;
  guardados?: number;
  compartidos?: number;
  me_gusta?: number;
  comentarios?: number;
  vistas?: number;
  interacciones?: number;
  seguidores?: number;
  visitas_perfil?: number;
}

export interface Slide {
  tipo: string;
  titulo: string;
  texto: string;
}

export interface PostDetalle extends PostResumen {
  guion: { slides: Slide[]; caption: string; hashtags: string[]; texto_alternativo: string; datos_por_verificar: string[]; animal: string } | null;
  revision: {
    criterios: { nombre: string; puntaje: number; comentario: string }[];
    datos: { afirmacion: string; veredicto: "confirmado" | "dudoso" | "falso"; fuente: string | null }[];
    correcciones: string[];
  } | null;
  brief: { angulo?: string; gancho?: string; justificacion?: string } | null;
  metricas: Metricas | null;
  carpeta: string | null;
  senal?: { tema: string; url: string; fuente: string; evidencia: string } | null;
}

export interface Resumen {
  nicho: string;
  demo: boolean;
  nube: boolean;
  pausado: boolean;
  estados: Record<string, number>;
  por_aprobar: number;
  revisar_manual: number;
  errores: number;
  tokens_hoy: number;
  presupuesto_tokens: number;
  publicados_hoy: number;
  max_posts_dia: number;
  proximos: PostResumen[];
  ultimo_publicado: PostResumen | null;
  senales_sin_usar: number;
  alertas: { clave: string; nivel: "urgente" | "aviso"; texto: string }[];
}

export interface Corte { grupo: string; posts: number; tasa: number | null; alcance_medio: number }

export interface FilaResultado extends PostResumen {
  metricas: Metricas | null;
  tasa: number | null;
  hora: number;
  dia: string;
}

export interface Resultados {
  dias: number;
  publicados: number;
  medidos: number;
  totales: Metricas;
  tasa_media: number | null;
  serie: { dia: string; posts: number; alcance: number; guardados: number; compartidos: number }[];
  posts: FilaResultado[];
  cortes: Record<"pilar" | "formato" | "voz" | "paleta" | "hora" | "gancho", Corte[]>;
  seguidores: { dia: string; seguidores: number }[];
  bajo_rendimiento: { mediana_tasa: number | null; mediana_alcance: number | null; posts: (FilaResultado & { motivos: ("tasa" | "alcance")[]; vs_tasa: number | null; vs_alcance: number | null })[] } | [];
  anterior: { publicados: number; medidos: number; totales: Metricas; tasa_media: number | null };
}

export interface Aporte {
  dias: number;
  embudo: { ideas: number; pasaron_revisor: number; aprobados_por_ti: number; publicados: number };
  por_estado: Record<string, number>;
  publicados_sin_editar: number;
  tasa_sin_editar: number | null;
  meta_sin_editar: number;
  rechazos_revisor: number;
  rechazos_tuyos: { id: number; tema: string; motivo: string }[];
  criterios: Record<string, number>;
  datos_verificados: Record<string, number>;
  uso: { agente: string; entrada: number; salida: number; busquedas: number; llamadas: number }[];
  uso_diario: { dia: string; tokens: number }[];
  tokens_total: number;
  tokens_por_post_listo: number | null;
  senales: { fuente: string; n: number; usadas: number }[];
  aprendizajes: { texto: string; creado: string }[];
  hipotesis: { enunciado: string; variable: string; estado: string; evidencia: string | null }[];
}

export interface Paleta { papel: string; acento: string; marcador: string }

export interface Nicho {
  slug: string;
  audiencia: string;
  promesa: string;
  objetivo_futuro?: string;
  pilares: string[];
  prohibido: string[];
  fuentes: { subreddits?: string[]; cuentas_referencia?: string[]; palabras_clave?: string[]; rss?: string[] };
  estilo_visual: { tinta: string; paletas: Record<string, Paleta>; papeles: string[]; composiciones: string[]; tipografia?: string };
  tono: { base: string; peludo_habla: string };
  cta: { principal: string; secundario: string };
  frecuencia: string;
  metrica_objetivo?: string;
}

export interface PromptAgente { agente: string; nombre: string; hace: string; prompt: string }

export interface Conexiones {
  instagram: { configurado: boolean; token: string | null };
  claude: { configurado: boolean; clave: string | null };
  r2: { configurado: boolean; variables: Record<string, boolean>; url_publica: string | null };
  limites: { presupuesto_tokens_dia: number; max_posts_dia: number };
  pendientes: { red: string; nombre: string; nota: string }[];
  nube: boolean;
}

export interface Corrida { inicio: string; fin: string; codigo: number; salida: string }

export interface Agenda {
  activa: boolean;
  corriendo: string | null;
  tareas: { id: string; comando: string; nombre: string; hora: string; dias: string; proxima: string }[];
  ultimos: Record<string, Corrida | null>;
}

export class ErrorApi extends Error {
  constructor(mensaje: string, public estado: number) { super(mensaje); }
}

// Si la sesión vence, App muestra otra vez el ingreso.
export const SESION_VENCIDA = "panel:sesion-vencida";

async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  const r = await fetch(ruta, {
    ...opciones,
    headers: { "Content-Type": "application/json", ...(opciones?.headers || {}) },
  });
  if (!r.ok) {
    if (r.status === 401 && ruta !== "/api/sesion") window.dispatchEvent(new Event(SESION_VENCIDA));
    let mensaje = `Error ${r.status}`;
    try {
      const cuerpo = await r.json();
      if (typeof cuerpo.detail === "string") mensaje = cuerpo.detail;
      else if (Array.isArray(cuerpo.detail)) mensaje = cuerpo.detail.map((d: { msg: string }) => d.msg).join(". ");
    } catch { /* respuesta sin JSON */ }
    throw new ErrorApi(mensaje, r.status);
  }
  return r.json();
}

const enviar = (cuerpo: unknown, metodo = "POST") => ({ method: metodo, body: JSON.stringify(cuerpo) });

export const api = {
  sesion: () => pedir<{ requiere: boolean; autenticado: boolean }>("/api/sesion"),
  entrar: (clave: string) => pedir<{ autenticado: boolean }>("/api/sesion", enviar({ clave })),
  salir: () => pedir<{ autenticado: boolean }>("/api/sesion", { method: "DELETE" }),
  resumen: () => pedir<Resumen>("/api/resumen"),
  posts: (estados?: Estado[]) => pedir<PostResumen[]>(`/api/posts${estados ? `?estados=${estados.join(",")}` : ""}`),
  post: (id: number) => pedir<PostDetalle>(`/api/posts/${id}`),
  calendario: (desde: Date, hasta: Date) =>
    pedir<PostResumen[]>(`/api/calendario?desde=${encodeURIComponent(desde.toISOString())}&hasta=${encodeURIComponent(hasta.toISOString())}`),
  resultados: (dias: number) => pedir<Resultados>(`/api/resultados?dias=${dias}`),
  aporte: (dias: number) => pedir<Aporte>(`/api/agente?dias=${dias}`),
  aprobar: (id: number, para: string | null) => pedir(`/api/posts/${id}/aprobar`, enviar({ para })),
  rechazar: (id: number, motivo: string) => pedir(`/api/posts/${id}/rechazar`, enviar({ motivo })),
  programar: (id: number, para: string | null) => pedir(`/api/posts/${id}/programar`, enviar({ para })),
  pausa: (activo: boolean) => pedir<{ pausado: boolean }>("/api/pausa", enviar({ activo })),
  nicho: () => pedir<{ archivo: string; nicho: Nicho }>("/api/nicho"),
  prompts: () => pedir<PromptAgente[]>("/api/nicho/prompts"),
  guardarNicho: (cambios: Partial<Nicho>) => pedir<{ nicho: Nicho }>("/api/nicho", enviar(cambios, "PUT")),
  conexiones: () => pedir<Conexiones>("/api/conexiones"),
  guardarClaves: (valores: Record<string, string>) => pedir<Conexiones>("/api/conexiones/claves", enviar({ valores })),
  probarInstagram: () => pedir<{ id: string; usuario: string }>("/api/conexiones/instagram/probar", { method: "POST" }),
  probarR2: () => pedir<{ url: string }>("/api/conexiones/r2/probar", { method: "POST" }),
  agenda: () => pedir<Agenda>("/api/agenda"),
  activarAgenda: (activa: boolean) => pedir<Agenda>("/api/agenda", enviar({ activa })),
  correrTarea: (comando: string) => pedir<Agenda>(`/api/agenda/${comando}/correr`, { method: "POST" }),
};

export const urlSlide = (id: number, n: number, version = "") => `/api/posts/${id}/slides/${n}${version ? `?v=${version}` : ""}`;
