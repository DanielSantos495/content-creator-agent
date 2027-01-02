// Dibujos "a mano" con roughjs, al estilo de un cuaderno: trazo de pulso, detalles simples.
// La semilla fija hace que el mismo slide salga igual en cada render; cambiarla da otra variación del trazo.
import roughjs from "roughjs";

type RoughGenerator = ReturnType<(typeof import("roughjs"))["default"]["generator"]>;
// roughjs se publica como CommonJS: según cómo se cargue, la API queda en .default.
const gen: RoughGenerator = ((roughjs as any).default ?? roughjs).generator();
type Figura = ReturnType<typeof gen.line>;
export type Dibujo = { vista: [number, number]; figuras: Figura[] };
// papel: color de fondo; si viene, la cabeza tapa las líneas del cuerpo que quedan detrás.
export type Tinta = { tinta: string; acento: string; relleno?: string; papel?: string; semilla: number };

export const POSES_PERRO = ["sentado", "parado", "echado", "jugando", "durmiendo", "olfateando"] as const;
export const POSES_GATO = ["sentado", "parado", "echado", "estirandose", "durmiendo"] as const;
export const COLAS = ["arriba", "moviendo", "baja", "gancho", "esponjada"] as const;
export const OBJETOS = [
  "pelota", "caja", "toalla", "vara", "cama", "arenera", "comedero", "correa", "rollo", "ventana", "cobija", "premio", "placa", "reloj",
] as const;
export type Cola = (typeof COLAS)[number];

// Estilos de trazo
const linea = (t: Tinta, extra = {}) => ({ stroke: t.tinta, strokeWidth: 5, roughness: 1.5, bowing: 1.3, seed: t.semilla, ...extra });
const cuerpo = (t: Tinta) =>
  linea(t, t.relleno ? { fill: t.relleno, fillStyle: "hachure", hachureGap: 14, fillWeight: 2.5, hachureAngle: -41 + (t.semilla % 30) }
    : t.papel ? { fill: t.papel, fillStyle: "solid" } : {});
const solido = (t: Tinta, color = t.tinta) => linea(t, { fill: color, fillStyle: "solid", strokeWidth: 3 });
const fino = (t: Tinta, color = t.tinta) => linea(t, { stroke: color, strokeWidth: 3 });
const manchas = (t: Tinta) => linea(t, { strokeWidth: 3, fill: t.tinta, fillStyle: "hachure", hachureGap: 7, fillWeight: 1.8 });

function ojo(t: Tinta, x: number, y: number, r: number, cerrado = false): Figura[] {
  if (cerrado) return [gen.path(`M${x - r} ${y} C${x - r / 2} ${y + r} ${x + r / 2} ${y + r} ${x + r} ${y}`, fino(t))];
  // Pupila ovalada y un brillo chico arriba a un lado: mirada viva. Un brillo grande al centro parece un ojo hipnotizado.
  return [
    gen.ellipse(x, y, r * 2, r * 2.4, { ...solido(t), roughness: 0.6 }),
    gen.circle(x + r * 0.38, y - r * 0.5, r * 0.62, { fill: "#FFFFFF", fillStyle: "solid", stroke: "none", roughness: 0, seed: t.semilla }),
  ];
}

function mejillas(t: Tinta, cx: number, cy: number, sep: number): Figura[] {
  const marcas = (x: number) => [0, 1, 2].map((i) => gen.line(x - 14 + i * 12, cy + 8, x - 8 + i * 12, cy - 6, fino(t, t.acento)));
  return [...marcas(cx - sep), ...marcas(cx + sep)];
}

const tapa = (t: Tinta, cx: number, cy: number, w: number, h: number): Figura[] =>
  t.papel ? [gen.ellipse(cx, cy, w * 0.97, h * 0.97, { fill: t.papel, fillStyle: "solid", stroke: "none", roughness: 0.3, seed: t.semilla })] : [];

// Cabeza de frente: así se ven los dos ojos y queda la cara expresiva de un dibujo infantil.
export function cabezaPerro(t: Tinta, cx: number, cy: number, d: number, dormido = false, lengua = true): Figura[] {
  return [
    ...tapa(t, cx, cy, d, d * 0.9),
    gen.ellipse(cx, cy, d, d * 0.9, cuerpo(t)),
    gen.path(`M${cx - d * 0.36} ${cy - d * 0.34} C${cx - d * 0.7} ${cy - d * 0.2} ${cx - d * 0.66} ${cy + d * 0.32} ${cx - d * 0.42} ${cy + d * 0.2} C${cx - d * 0.36} ${cy} ${cx - d * 0.34} ${cy - d * 0.2} ${cx - d * 0.36} ${cy - d * 0.34}`, solido(t)),
    gen.path(`M${cx + d * 0.36} ${cy - d * 0.34} C${cx + d * 0.7} ${cy - d * 0.2} ${cx + d * 0.66} ${cy + d * 0.32} ${cx + d * 0.42} ${cy + d * 0.2} C${cx + d * 0.36} ${cy} ${cx + d * 0.34} ${cy - d * 0.2} ${cx + d * 0.36} ${cy - d * 0.34}`, solido(t)),
    gen.ellipse(cx + d * 0.17, cy - d * 0.07, d * 0.3, d * 0.28, manchas(t)),
    ...ojo(t, cx - d * 0.17, cy - d * 0.07, d * 0.065, dormido),
    ...ojo(t, cx + d * 0.17, cy - d * 0.07, d * 0.065, dormido),
    gen.ellipse(cx, cy + d * 0.22, d * 0.44, d * 0.3, linea(t, { strokeWidth: 4 })),
    gen.ellipse(cx, cy + d * 0.14, d * 0.15, d * 0.1, solido(t)),
    gen.path(`M${cx} ${cy + d * 0.19} L${cx} ${cy + d * 0.26} M${cx - d * 0.1} ${cy + d * 0.27} C${cx - d * 0.05} ${cy + d * 0.32} ${cx} ${cy + d * 0.3} ${cx} ${cy + d * 0.26} C${cx} ${cy + d * 0.3} ${cx + d * 0.05} ${cy + d * 0.32} ${cx + d * 0.1} ${cy + d * 0.27}`, fino(t)),
    ...(lengua && !dormido ? [gen.path(`M${cx - d * 0.04} ${cy + d * 0.3} C${cx - d * 0.04} ${cy + d * 0.4} ${cx + d * 0.04} ${cy + d * 0.4} ${cx + d * 0.04} ${cy + d * 0.3}`, solido(t, t.acento))] : []),
    ...mejillas(t, cx, cy + d * 0.08, d * 0.3),
    gen.path(`M${cx - d * 0.06} ${cy - d * 0.44} L${cx - d * 0.02} ${cy - d * 0.52} L${cx + d * 0.03} ${cy - d * 0.44}`, fino(t)),
  ];
}

export function cabezaGato(t: Tinta, cx: number, cy: number, d: number, dormido = false): Figura[] {
  const e = (x1: number, y1: number, x2: number, y2: number, x3: number, y3: number) =>
    gen.path(`M${cx + x1 * d} ${cy + y1 * d} L${cx + x2 * d} ${cy + y2 * d} L${cx + x3 * d} ${cy + y3 * d}`, linea(t));
  return [
    ...tapa(t, cx, cy, d, d * 0.88),
    gen.ellipse(cx, cy, d, d * 0.88, cuerpo(t)),
    e(-0.4, -0.22, -0.42, -0.66, -0.12, -0.42), e(0.4, -0.22, 0.42, -0.66, 0.12, -0.42),
    gen.path(`M${cx - d * 0.36} ${cy - d * 0.3} L${cx - d * 0.37} ${cy - d * 0.52} L${cx - d * 0.2} ${cy - d * 0.4}`, fino(t)),
    gen.path(`M${cx + d * 0.36} ${cy - d * 0.3} L${cx + d * 0.37} ${cy - d * 0.52} L${cx + d * 0.2} ${cy - d * 0.4}`, fino(t)),
    ...[-0.08, 0, 0.08].map((x) => gen.line(cx + x * d, cy - d * 0.42, cx + x * d * 1.2, cy - d * 0.28, fino(t))),
    ...ojo(t, cx - d * 0.18, cy - d * 0.02, d * 0.07, dormido),
    ...ojo(t, cx + d * 0.18, cy - d * 0.02, d * 0.07, dormido),
    gen.path(`M${cx - d * 0.06} ${cy + d * 0.1} L${cx + d * 0.06} ${cy + d * 0.1} L${cx} ${cy + d * 0.17} Z`, solido(t, t.acento)),
    gen.path(`M${cx} ${cy + d * 0.17} C${cx - d * 0.02} ${cy + d * 0.25} ${cx - d * 0.1} ${cy + d * 0.25} ${cx - d * 0.12} ${cy + d * 0.2} M${cx} ${cy + d * 0.17} C${cx + d * 0.02} ${cy + d * 0.25} ${cx + d * 0.1} ${cy + d * 0.25} ${cx + d * 0.12} ${cy + d * 0.2}`, fino(t)),
    ...[-1, 1].flatMap((s) => [
      gen.line(cx + s * d * 0.22, cy + d * 0.14, cx + s * d * 0.62, cy + d * 0.06, fino(t)),
      gen.line(cx + s * d * 0.22, cy + d * 0.2, cx + s * d * 0.62, cy + d * 0.24, fino(t)),
    ]),
    ...mejillas(t, cx, cy + d * 0.08, d * 0.32),
  ];
}

function collar(t: Tinta, x1: number, y1: number, x2: number, y2: number): Figura[] {
  const mx = (x1 + x2) / 2;
  return [
    gen.path(`M${x1} ${y1} C${x1 + (mx - x1) / 2} ${y1 + 22} ${mx + (x2 - mx) / 2} ${y2 + 22} ${x2} ${y2}`, linea(t, { stroke: t.acento, strokeWidth: 9 })),
    gen.circle(mx, (y1 + y2) / 2 + 30, 26, solido(t, t.acento)),
  ];
}

function pata(t: Tinta, x: number, y: number): Figura[] {
  return [gen.ellipse(x, y, 52, 26, linea(t, { strokeWidth: 4 })), gen.line(x - 8, y - 10, x - 8, y + 2, fino(t)), gen.line(x + 8, y - 10, x + 8, y + 2, fino(t))];
}

function colaGato(t: Tinta, x: number, y: number, tipo: Cola): Figura[] {
  const g = linea(t, { strokeWidth: 8 });
  switch (tipo) {
    case "gancho": return [gen.path(`M${x} ${y} C${x + 20} ${y - 80} ${x + 10} ${y - 150} ${x + 30} ${y - 190} C${x + 40} ${y - 210} ${x + 70} ${y - 205} ${x + 66} ${y - 180}`, g)];
    case "esponjada": return [
      gen.path(`M${x} ${y} L${x + 14} ${y - 30} L${x - 4} ${y - 50} L${x + 18} ${y - 80} L${x} ${y - 104} L${x + 22} ${y - 130} L${x + 4} ${y - 156} L${x + 20} ${y - 186}`, linea(t, { strokeWidth: 5 })),
      gen.path(`M${x + 30} ${y} L${x + 46} ${y - 34} L${x + 30} ${y - 56} L${x + 52} ${y - 86} L${x + 36} ${y - 112} L${x + 54} ${y - 140} L${x + 38} ${y - 166} L${x + 44} ${y - 190}`, linea(t, { strokeWidth: 5 })),
    ];
    case "baja": return [gen.path(`M${x} ${y} C${x + 40} ${y + 30} ${x + 50} ${y + 90} ${x + 20} ${y + 120}`, g)];
    case "moviendo": return [
      gen.path(`M${x} ${y} C${x + 60} ${y - 20} ${x + 110} ${y - 30} ${x + 150} ${y - 10}`, g),
      gen.path(`M${x + 120} ${y - 60} C${x + 140} ${y - 70} ${x + 160} ${y - 64} ${x + 172} ${y - 50}`, fino(t)),
      gen.path(`M${x + 120} ${y + 40} C${x + 140} ${y + 50} ${x + 160} ${y + 44} ${x + 172} ${y + 30}`, fino(t)),
    ];
    default: return [gen.path(`M${x} ${y} C${x + 10} ${y - 80} ${x + 4} ${y - 150} ${x + 14} ${y - 200}`, g), gen.line(x + 2, y - 60, x + 22, y - 66, fino(t)), gen.line(x + 4, y - 110, x + 24, y - 114, fino(t))];
  }
}

function colaPerro(t: Tinta, x: number, y: number, tipo: Cola): Figura[] {
  const g = linea(t, { strokeWidth: 8 });
  if (tipo === "baja") return [gen.path(`M${x} ${y} C${x + 20} ${y + 40} ${x + 10} ${y + 80} ${x - 10} ${y + 100}`, g)];
  if (tipo === "arriba") return [gen.path(`M${x} ${y} C${x + 10} ${y - 60} ${x + 20} ${y - 110} ${x + 10} ${y - 150}`, g)];
  return [
    gen.path(`M${x} ${y} C${x + 40} ${y - 30} ${x + 60} ${y - 70} ${x + 50} ${y - 110}`, g),
    gen.path(`M${x + 70} ${y - 140} C${x + 80} ${y - 150} ${x + 96} ${y - 150} ${x + 104} ${y - 140}`, fino(t)),
    gen.path(`M${x + 96} ${y - 100} C${x + 108} ${y - 104} ${x + 120} ${y - 98} ${x + 124} ${y - 86}`, fino(t)),
  ];
}

function zzz(t: Tinta, x: number, y: number): Figura[] {
  const z = (x0: number, y0: number, s: number) => gen.path(`M${x0} ${y0} L${x0 + s} ${y0} L${x0} ${y0 + s} L${x0 + s} ${y0 + s}`, fino(t));
  return [z(x, y, 34), z(x + 44, y - 46, 26), z(x + 80, y - 82, 18)];
}

// Poses de perro
export function perro(pose: string, t: Tinta, cola: Cola = "moviendo"): Dibujo {
  switch (pose) {
    case "parado": return { vista: [600, 440], figuras: [
      gen.ellipse(300, 260, 300, 150, cuerpo(t)), gen.ellipse(260, 240, 70, 50, manchas(t)),
      gen.line(200, 320, 196, 410, linea(t)), gen.line(240, 326, 240, 412, linea(t)), gen.line(360, 326, 362, 412, linea(t)), gen.line(400, 318, 404, 410, linea(t)),
      ...pata(t, 192, 414), ...pata(t, 244, 416), ...pata(t, 366, 416), ...pata(t, 408, 414),
      ...colaPerro(t, 448, 236, cola), ...cabezaPerro(t, 160, 150, 200), ...collar(t, 106, 232, 214, 232),
    ] };
    case "echado": return { vista: [600, 340], figuras: [
      gen.ellipse(340, 230, 380, 140, cuerpo(t)), gen.ellipse(400, 210, 80, 54, manchas(t)),
      gen.path("M120 290 L250 296", linea(t)), gen.path("M110 310 L240 316", linea(t)), ...pata(t, 114, 292), ...pata(t, 104, 312),
      ...colaPerro(t, 528, 240, cola === "moviendo" ? "moviendo" : "baja"), ...cabezaPerro(t, 160, 160, 210),
    ] };
    // Reverencia de juego: pecho y patas delanteras al suelo, cola arriba. La cabeza no se cruza con el cuerpo.
    case "jugando": return { vista: [660, 440], figuras: [
      gen.path("M190 300 C250 240 380 180 460 170 C530 162 550 240 500 270 C440 300 330 384 250 386 C200 388 180 340 190 300 Z", cuerpo(t)),
      gen.ellipse(410, 230, 70, 46, manchas(t)),
      gen.line(452, 280, 456, 398, linea(t)), gen.line(496, 262, 504, 394, linea(t)), ...pata(t, 458, 402), ...pata(t, 508, 398),
      gen.path("M262 362 L118 388", linea(t)), gen.path("M258 380 L108 404", linea(t)), ...pata(t, 112, 390), ...pata(t, 102, 406),
      ...colaPerro(t, 520, 196, cola), ...cabezaPerro(t, 150, 245, 190),
    ] };
    // Olfateando: de pie, con la cabeza abajo y la nariz pegada al suelo.
    case "olfateando": return { vista: [620, 440], figuras: [
      gen.ellipse(370, 200, 360, 160, cuerpo(t)), gen.ellipse(430, 180, 70, 50, manchas(t)),
      gen.line(320, 268, 318, 410, linea(t)), gen.line(360, 276, 360, 412, linea(t)), gen.line(450, 276, 452, 412, linea(t)), gen.line(490, 266, 494, 410, linea(t)),
      ...pata(t, 314, 414), ...pata(t, 364, 416), ...pata(t, 456, 416), ...pata(t, 498, 414),
      ...colaPerro(t, 544, 180, cola), ...cabezaPerro(t, 200, 296, 200, false, false),
      ...[0, 1].map((k) => gen.path(`M${74 - k * 26} ${404 - k * 16} C${62 - k * 26} ${394 - k * 16} ${62 - k * 26} ${378 - k * 16} ${74 - k * 26} ${368 - k * 16}`, fino(t))),
    ] };
    case "durmiendo": return { vista: [520, 360], figuras: [
      gen.ellipse(280, 240, 400, 200, cuerpo(t)), gen.ellipse(340, 210, 90, 60, manchas(t)),
      gen.path("M470 260 C500 300 440 340 380 330", linea(t, { strokeWidth: 8 })),
      ...cabezaPerro(t, 160, 230, 190, true), ...zzz(t, 330, 110),
    ] };
    default: return { vista: [500, 520], figuras: [
      gen.path("M110 500 C70 400 110 270 230 260 C350 270 390 400 350 500 Z", cuerpo(t)),
      gen.path("M206 300 L218 318 L230 300 L242 318 L254 300", fino(t)), gen.ellipse(300, 410, 60, 44, manchas(t)),
      gen.line(190, 380, 186, 470, linea(t)), gen.line(270, 380, 274, 470, linea(t)), ...pata(t, 184, 478), ...pata(t, 278, 478),
      ...colaPerro(t, 350, 470, cola), ...cabezaPerro(t, 230, 160, 230), ...collar(t, 166, 248, 294, 248),
    ] };
  }
}

// Poses de gato
export function gato(pose: string, t: Tinta, cola: Cola = "arriba"): Dibujo {
  const rayas = (x: number, y: number, n: number, paso: number) =>
    Array.from({ length: n }, (_, i) => gen.path(`M${x + i * paso} ${y} C${x + i * paso + 6} ${y + 16} ${x + i * paso - 4} ${y + 30} ${x + i * paso + 4} ${y + 44}`, fino(t)));
  switch (pose) {
    case "parado": return { vista: [640, 460], figuras: [
      gen.ellipse(310, 290, 280, 130, cuerpo(t)), ...rayas(270, 238, 4, 36),
      gen.line(210, 340, 206, 430, linea(t)), gen.line(250, 346, 250, 432, linea(t)), gen.line(370, 346, 372, 432, linea(t)), gen.line(410, 336, 414, 430, linea(t)),
      ...pata(t, 202, 434), ...pata(t, 254, 436), ...pata(t, 376, 436), ...pata(t, 418, 434),
      ...colaGato(t, 448, 270, cola), ...cabezaGato(t, 170, 190, 190),
    ] };
    case "echado": return { vista: [560, 360], figuras: [
      gen.path("M110 330 C90 250 150 190 280 190 C420 190 500 240 490 330 Z", cuerpo(t)), ...rayas(300, 210, 4, 34),
      gen.path("M480 320 C520 300 520 250 480 246 C460 246 452 262 464 272", linea(t, { strokeWidth: 8 })),
      ...cabezaGato(t, 180, 180, 190, false),
    ] };
    // Estirándose: patas delanteras hacia adelante en el suelo, cola arriba. Misma lógica que el perro jugando.
    case "estirandose": return { vista: [640, 440], figuras: [
      gen.path("M190 310 C250 245 380 185 460 176 C528 170 546 244 498 272 C440 302 330 384 250 386 C200 388 180 350 190 310 Z", cuerpo(t)),
      ...rayas(360, 205, 4, 32),
      gen.line(452, 282, 456, 398, linea(t)), gen.line(494, 266, 502, 394, linea(t)), ...pata(t, 458, 402), ...pata(t, 506, 398),
      gen.path("M262 362 L118 388", linea(t)), gen.path("M258 380 L108 404", linea(t)), ...pata(t, 112, 390), ...pata(t, 102, 406),
      ...colaGato(t, 512, 200, cola), ...cabezaGato(t, 150, 262, 180),
    ] };
    case "durmiendo": return { vista: [480, 340], figuras: [
      gen.ellipse(250, 220, 380, 200, cuerpo(t)), ...rayas(260, 150, 4, 34),
      gen.path("M430 240 C460 300 360 340 250 320 C200 312 170 300 150 290", linea(t, { strokeWidth: 8 })),
      ...cabezaGato(t, 140, 210, 170, true), ...zzz(t, 320, 90),
    ] };
    default: return { vista: [460, 540], figuras: [
      gen.path("M110 520 C70 420 110 290 220 280 C330 290 370 420 330 520 Z", cuerpo(t)), ...rayas(250, 360, 3, 30),
      gen.line(180, 400, 178, 490, linea(t)), gen.line(260, 400, 262, 490, linea(t)), ...pata(t, 176, 498), ...pata(t, 264, 498),
      ...(cola === "arriba" ? [gen.path("M330 500 C400 500 420 440 380 410 C360 396 340 410 350 426", linea(t, { strokeWidth: 8 }))] : colaGato(t, 330, 500, cola)),
      ...cabezaGato(t, 220, 180, 230),
    ] };
  }
}

// Objetos que acompañan al animal según el tema del slide
export function objeto(nombre: string, t: Tinta): Dibujo {
  const l = linea(t), f = fino(t), a = solido(t, t.acento), r = linea(t, { fill: t.acento, fillStyle: "hachure", hachureGap: 10, fillWeight: 2 });
  switch (nombre) {
    case "pelota": return { vista: [220, 220], figuras: [gen.circle(110, 120, 170, r), gen.path("M40 90 C90 120 130 120 180 90", f), gen.path("M40 150 C90 120 130 120 180 150", f)] };
    case "caja": return { vista: [300, 260], figuras: [
      gen.rectangle(40, 90, 220, 150, l), gen.path("M40 90 L10 40 L200 40 L260 90", l), gen.line(200, 40, 290, 60, l), gen.line(290, 60, 260, 90, l),
      gen.circle(110, 170, 50, f), gen.circle(190, 180, 40, f), gen.line(60, 110, 120, 110, linea(t, { stroke: t.acento, strokeWidth: 8 })),
    ] };
    case "toalla": return { vista: [320, 200], figuras: [
      gen.path("M30 120 C30 60 110 50 140 90 C160 120 120 150 100 130", l), gen.rectangle(110, 80, 190, 90, r),
      gen.circle(200, 60, 18, a), gen.circle(250, 50, 14, a), gen.circle(160, 40, 12, a),
    ] };
    case "vara": return { vista: [320, 320], figuras: [
      gen.line(20, 300, 160, 60, linea(t, { strokeWidth: 8 })), gen.path("M160 60 C220 40 250 120 230 200", f),
      gen.path("M222 196 C250 200 270 230 250 260 C230 240 214 220 222 196", r), gen.path("M232 200 C210 230 200 260 214 290", f),
    ] };
    case "cama": return { vista: [360, 220], figuras: [
      gen.ellipse(180, 140, 330, 130, r), gen.ellipse(180, 120, 240, 70, l), gen.path("M60 150 C120 180 240 180 300 150", f),
    ] };
    case "arenera": return { vista: [340, 220], figuras: [
      gen.path("M30 80 L310 80 L280 200 L60 200 Z", l), gen.path("M50 90 C90 70 130 100 170 84 C210 70 250 96 290 86", f),
      ...[90, 150, 220, 260].map((x, i) => gen.circle(x, 110 + (i % 2) * 14, 8, a)),
    ] };
    case "comedero": return { vista: [280, 180], figuras: [
      gen.path("M30 70 L250 70 L220 160 L60 160 Z", r), gen.ellipse(140, 70, 220, 40, l),
      ...[90, 120, 150, 180].map((x, i) => gen.circle(x, 60 - (i % 2) * 8, 18, solido(t))),
    ] };
    case "correa": return { vista: [300, 260], figuras: [
      gen.path("M30 40 C120 20 200 100 160 160 C130 210 220 240 270 210", linea(t, { stroke: t.acento, strokeWidth: 10 })),
      gen.ellipse(40, 40, 60, 40, linea(t, { strokeWidth: 8 })), gen.circle(270, 210, 22, l),
    ] };
    case "rollo": return { vista: [200, 260], figuras: [
      gen.rectangle(50, 60, 100, 170, r), gen.ellipse(100, 60, 100, 34, l), gen.ellipse(100, 230, 100, 34, l),
      gen.path("M50 60 L70 30 L130 30 L150 60", f), gen.path("M50 230 L70 255 L130 255 L150 230", f),
    ] };
    case "ventana": return { vista: [300, 320], figuras: [
      gen.rectangle(30, 20, 240, 260, l), gen.line(150, 20, 150, 280, f), gen.line(30, 150, 270, 150, f),
      gen.path("M70 80 C80 70 90 70 96 80 C102 70 112 70 120 80", f), gen.path("M190 110 C198 102 206 102 212 110 C218 102 226 102 232 110", f),
      gen.rectangle(10, 280, 280, 26, r),
    ] };
    // Cobija arrugada en el suelo, vista de lado: baja y ancha, con pliegues.
    case "cobija": return { vista: [380, 130], figuras: [
      gen.path("M12 112 C20 70 70 58 120 64 C170 44 230 70 270 56 C320 44 366 70 368 112 C300 126 80 128 12 112 Z", r),
      gen.path("M90 70 C110 86 120 100 112 116 M200 60 C214 80 222 98 214 118 M300 58 C312 78 316 96 306 116", f),
      gen.path("M368 112 C372 96 362 86 350 92", f),
    ] };
    case "premio": return { vista: [260, 160], figuras: [
      gen.path("M70 60 C40 30 10 60 40 80 C10 100 40 130 70 100 L190 100 C220 130 250 100 220 80 C250 60 220 30 190 60 Z", r),
    ] };
    case "placa": return { vista: [240, 240], figuras: [
      gen.path("M60 40 C100 20 140 20 180 40", linea(t, { stroke: t.acento, strokeWidth: 10 })), gen.circle(120, 60, 24, l),
      gen.path("M120 80 L60 120 L80 200 L160 200 L180 120 Z", r), gen.line(90, 140, 150, 140, f), gen.line(95, 165, 145, 165, f),
    ] };
    case "reloj": return { vista: [240, 260], figuras: [
      gen.circle(120, 140, 190, l), gen.line(120, 140, 120, 80, linea(t, { strokeWidth: 7 })), gen.line(120, 140, 160, 160, linea(t, { strokeWidth: 7 })),
      gen.circle(60, 40, 50, r), gen.circle(180, 40, 50, r),
    ] };
    default: return { vista: [100, 90], figuras: huella(t).figuras };
  }
}

export function huella(t: Tinta): Dibujo {
  const s = solido(t, t.acento);
  return { vista: [100, 90], figuras: [
    gen.ellipse(12, 38, 18, 26, s), gen.ellipse(36, 16, 20, 28, s), gen.ellipse(64, 16, 20, 28, s), gen.ellipse(88, 38, 18, 26, s),
    gen.path("M50 38 C68 38 82 58 80 72 C78 86 62 84 50 82 C38 84 22 86 20 72 C18 58 32 38 50 38 Z", s),
  ] };
}

export function circulo(tinta: string, semilla: number): Dibujo {
  return { vista: [200, 200], figuras: [gen.circle(100, 100, 168, { stroke: tinta, strokeWidth: 6, roughness: 2.2, seed: semilla })] };
}

export function subrayado(tinta: string, ancho: number, semilla: number, grosor = 14): Dibujo {
  return { vista: [ancho, 40], figuras: [gen.path(`M6 26 C${ancho * 0.3} 14 ${ancho * 0.7} 34 ${ancho - 6} 18`, { stroke: tinta, strokeWidth: grosor, roughness: 2, seed: semilla })] };
}

export function suelo(tinta: string, ancho: number, semilla: number): Dibujo {
  return { vista: [ancho, 30], figuras: [
    gen.line(10, 16, ancho - 10, 14, { stroke: tinta, strokeWidth: 4, roughness: 1.8, seed: semilla }),
    ...[0.2, 0.5, 0.8].map((p) => gen.line(ancho * p, 24, ancho * p + 30, 24, { stroke: tinta, strokeWidth: 3, roughness: 1.5, seed: semilla + 1 })),
  ] };
}

export function Trazo({ dibujo, ancho, alto }: { dibujo: Dibujo; ancho?: number; alto?: number }) {
  const [w, h] = dibujo.vista;
  const a = ancho ?? ((alto ?? h) * w) / h;
  return (
    <svg width={a} height={(a * h) / w} viewBox={`0 0 ${w} ${h}`}>
      {dibujo.figuras.flatMap((f, i) =>
        gen.toPaths(f).map((p, j) => (
          <path key={`${i}-${j}`} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill={p.fill || "none"} strokeLinecap="round" strokeLinejoin="round" />
        )),
      )}
    </svg>
  );
}
