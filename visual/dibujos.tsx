// Dibujos "a mano" con roughjs: cada trazo sale con el temblor de una línea hecha a pulso.
// La semilla fija hace que el mismo slide salga igual en cada render, y cambiarla da variaciones.
import roughjs from "roughjs";
type RoughGenerator = ReturnType<(typeof import("roughjs"))["default"]["generator"]>;

// roughjs se publica como CommonJS: según cómo se cargue, la API queda en .default.
const gen: RoughGenerator = ((roughjs as any).default ?? roughjs).generator();
type Figura = ReturnType<typeof gen.line>;
export type Dibujo = { vista: [number, number]; figuras: Figura[] };

const opciones = (tinta: string, semilla: number, relleno?: string) => ({
  stroke: tinta, strokeWidth: 5, roughness: 1.6, bowing: 1.4, seed: semilla,
  fill: relleno, fillStyle: "hachure", hachureGap: 14, fillWeight: 2.5, hachureAngle: -41 + (semilla % 30),
});

export function perroSentado(tinta: string, semilla: number, relleno?: string): Dibujo {
  const o = opciones(tinta, semilla, relleno), l = { ...o, fill: undefined }, s = { ...o, fill: tinta, fillStyle: "solid" };
  return { vista: [440, 420], figuras: [
    gen.ellipse(200, 250, 210, 170, o), gen.circle(300, 120, 140, o),
    gen.path("M262 70 C230 40 215 95 238 140 C250 120 262 100 262 70", s),
    gen.path("M360 120 C395 125 400 150 372 160", l), gen.circle(386, 132, 10, s), gen.circle(318, 108, 8, s),
    gen.path("M345 172 C352 190 368 190 372 176", l),
    gen.line(150, 320, 150, 390, l), gen.line(230, 325, 232, 392, l), gen.line(130, 392, 168, 392, l), gen.line(214, 394, 252, 394, l),
    gen.path("M100 240 C40 200 30 140 70 110", { ...l, strokeWidth: 7 }),
    gen.path("M40 95 C30 85 26 70 30 58", l), gen.path("M92 84 C96 70 104 62 114 58", l),
  ] };
}

export function perroEchado(tinta: string, semilla: number, relleno?: string): Dibujo {
  const o = opciones(tinta, semilla, relleno), l = { ...o, fill: undefined }, s = { ...o, fill: tinta, fillStyle: "solid" };
  return { vista: [520, 300], figuras: [
    gen.ellipse(230, 200, 330, 130, o), gen.circle(400, 150, 130, o),
    gen.path("M368 100 C336 80 330 140 350 180 C364 160 372 130 368 100", s),
    gen.path("M455 145 C488 150 492 175 462 184", l), gen.circle(478, 158, 9, s),
    gen.path("M410 135 C418 128 428 128 434 135", l),
    gen.path("M300 255 C340 262 390 262 430 252", l), gen.path("M310 262 C350 272 400 272 440 262", l),
    gen.path("M68 200 C30 210 20 240 40 262", { ...l, strokeWidth: 7 }),
    gen.path("M120 60 C126 48 136 48 140 58 C146 46 158 48 158 60 C158 76 140 84 140 90 C138 84 120 76 120 60", { ...l, strokeWidth: 3 }),
  ] };
}

export function gatoSentado(tinta: string, semilla: number, relleno?: string): Dibujo {
  const o = opciones(tinta, semilla, relleno), l = { ...o, fill: undefined }, s = { ...o, fill: tinta, fillStyle: "solid" };
  return { vista: [400, 440], figuras: [
    gen.path("M120 400 C80 330 110 220 200 210 C290 220 320 330 280 400 Z", o),
    gen.circle(200, 150, 150, o),
    gen.path("M140 110 L130 40 L185 82", l), gen.path("M260 110 L270 40 L215 82", l),
    gen.circle(170, 145, 9, s), gen.circle(230, 145, 9, s),
    gen.path("M192 170 L208 170 L200 180 Z", s), gen.path("M200 180 C194 192 182 192 178 184 M200 180 C206 192 218 192 222 184", l),
    gen.path("M150 175 L90 165 M150 185 L92 195 M250 175 L310 165 M250 185 L308 195", { ...l, strokeWidth: 3 }),
    gen.line(165, 330, 165, 400, l), gen.line(235, 330, 235, 400, l),
    gen.path("M280 390 C350 400 380 340 340 300", { ...l, strokeWidth: 7 }),
  ] };
}

export function gatoEchado(tinta: string, semilla: number, relleno?: string): Dibujo {
  // Gato "en pan": echado con las patas escondidas.
  const o = opciones(tinta, semilla, relleno), l = { ...o, fill: undefined }, s = { ...o, fill: tinta, fillStyle: "solid" };
  return { vista: [460, 330], figuras: [
    gen.path("M70 310 C50 230 110 170 230 170 C350 170 420 220 410 310 Z", o),
    gen.circle(150, 150, 150, o),
    gen.path("M92 112 L84 40 L136 82", l), gen.path("M208 112 L216 40 L164 82", l),
    gen.path("M112 150 C118 158 128 158 134 150 M166 150 C172 158 182 158 188 150", l),
    gen.path("M142 172 L158 172 L150 181 Z", s), gen.path("M150 181 C145 191 135 191 131 185 M150 181 C155 191 165 191 169 185", l),
    gen.path("M100 175 L44 166 M100 186 L46 196 M200 175 L256 166 M200 186 L254 196", { ...l, strokeWidth: 3 }),
    gen.path("M405 300 C440 280 440 240 400 236 C380 236 372 252 384 262", { ...l, strokeWidth: 7 }),
    gen.path("M300 60 C306 48 316 48 320 58 C326 46 338 48 338 60 C338 76 320 84 320 90 C318 84 300 76 300 60", { ...l, strokeWidth: 3 }),
  ] };
}

export function huella(tinta: string, semilla: number): Dibujo {
  const s = { ...opciones(tinta, semilla, tinta), fillStyle: "solid", strokeWidth: 3 };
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

export function Trazo({ dibujo, ancho }: { dibujo: Dibujo; ancho: number }) {
  const [w, h] = dibujo.vista;
  return (
    <svg width={ancho} height={(ancho * h) / w} viewBox={`0 0 ${w} ${h}`}>
      {dibujo.figuras.flatMap((f, i) =>
        gen.toPaths(f).map((p, j) => (
          <path key={`${i}-${j}`} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill={p.fill || "none"} strokeLinecap="round" strokeLinejoin="round" />
        )),
      )}
    </svg>
  );
}
