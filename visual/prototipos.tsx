// Prototipos de estilo visual: el mismo post en 3 direcciones. Uso: npx tsx prototipos.tsx <carpeta>
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import satori from "satori";
import sharp from "sharp";
import rough from "roughjs";

const require = createRequire(import.meta.url);
const fuente = (pkg: string, archivo: string) => readFileSync(require.resolve(`@fontsource/${pkg}/files/${archivo}`));
const FUENTES = [
  { name: "Caveat", data: fuente("caveat", "caveat-latin-700-normal.woff"), weight: 700 as const },
  { name: "Nunito", data: fuente("nunito", "nunito-latin-400-normal.woff"), weight: 400 as const },
  { name: "Nunito", data: fuente("nunito", "nunito-latin-800-normal.woff"), weight: 800 as const },
  { name: "Fraunces", data: fuente("fraunces", "fraunces-latin-900-normal.woff"), weight: 900 as const },
  { name: "Fraunces", data: fuente("fraunces", "fraunces-latin-600-normal.woff"), weight: 600 as const },
];
const W = 1080, H = 1350;
const gen = rough.generator();

// Convierte figuras de roughjs en <path> para Satori.
function Trazo({ figuras, ancho, alto, vista }: { figuras: any[]; ancho: number; alto: number; vista: string }) {
  return (
    <svg width={ancho} height={alto} viewBox={vista}>
      {figuras.flatMap((f, i) =>
        gen.toPaths(f).map((p: any, j: number) => (
          <path key={`${i}-${j}`} d={p.d} stroke={p.stroke} strokeWidth={p.strokeWidth} fill={p.fill || "none"} strokeLinecap="round" strokeLinejoin="round" />
        )),
      )}
    </svg>
  );
}

// Perro sentado de lado, dibujado "a mano" con roughjs. semilla fija para que salga igual en cada render.
function perro(tinta: string, relleno: string | undefined, semilla: number) {
  const o = { stroke: tinta, strokeWidth: 5, roughness: 1.6, bowing: 1.4, seed: semilla, fill: relleno, fillStyle: "hachure", hachureGap: 14, fillWeight: 2.5 };
  const l = { ...o, fill: undefined };
  return [
    gen.ellipse(200, 250, 210, 170, o), // cuerpo
    gen.circle(300, 120, 140, o), // cabeza
    gen.path("M262 70 C230 40 215 95 238 140 C250 120 262 100 262 70", { ...o, fill: tinta, fillStyle: "solid" }), // oreja
    gen.path("M360 120 C395 125 400 150 372 160", l), // hocico
    gen.circle(386, 132, 10, { ...o, fill: tinta, fillStyle: "solid" }), // nariz
    gen.circle(318, 108, 8, { ...o, fill: tinta, fillStyle: "solid" }), // ojo
    gen.path("M345 172 C352 190 368 190 372 176", l), // boca
    gen.line(150, 320, 150, 390, l), gen.line(230, 325, 232, 392, l), // patas
    gen.line(130, 392, 168, 392, l), gen.line(214, 394, 252, 394, l),
    gen.path("M100 240 C40 200 30 140 70 110", { ...l, strokeWidth: 7 }), // cola
    gen.path("M40 95 C30 85 26 70 30 58", l), gen.path("M92 84 C96 70 104 62 114 58", l), // movimiento
  ];
}

function grano(denso: number) {
  const px = Buffer.alloc(W * H * 4);
  for (let i = 0; i < W * H; i++) {
    const v = Math.random() * 255;
    px[i * 4] = px[i * 4 + 1] = px[i * 4 + 2] = v;
    px[i * 4 + 3] = denso;
  }
  return sharp(px, { raw: { width: W, height: H, channels: 4 } }).png().toBuffer();
}

const POST = {
  portada: { titulo: "Mover la cola no siempre es alegría", texto: "Míralo antes de saludar a un perro" },
  contenido: { n: 1, titulo: "Suelta y a media altura", texto: "Cuerpo flojo y cola que va de lado a lado: está cómodo. Ahí sí, salúdalo." },
  cierre: { titulo: "¿Cómo la mueve el tuyo?", texto: "Guárdalo para el próximo paseo y cuéntame abajo." },
};

// A. Cuaderno: papel, tinta, marcador y letra a mano.
const A = { papel: "#FBF5E9", tinta: "#2A221C", marcador: "#F4B23E", acento: "#E8743B" };
function Subrayado({ ancho, color, semilla }: { ancho: number; color: string; semilla: number }) {
  return <Trazo ancho={ancho} alto={40} vista={`0 0 ${ancho} 40`} figuras={[gen.path(`M6 26 C${ancho * 0.3} 14 ${ancho * 0.7} 34 ${ancho - 6} 18`, { stroke: color, strokeWidth: 14, roughness: 2, seed: semilla })]} />;
}
function Cinta() {
  return <div style={{ position: "absolute", top: 40, left: 420, width: 240, height: 64, background: "rgba(244,178,62,0.55)", transform: "rotate(-4deg)" }} />;
}
const baseA = { display: "flex", flexDirection: "column" as const, width: W, height: H, background: A.papel, color: A.tinta, padding: 96, boxSizing: "border-box" as const, position: "relative" as const };
const estiloA = {
  portada: () => (
    <div style={{ ...baseA, justifyContent: "space-between" }}>
      <Cinta />
      <div style={{ display: "flex", justifyContent: "center", marginTop: 60 }}>
        <Trazo ancho={560} alto={560} vista="0 0 440 420" figuras={perro(A.tinta, A.marcador, 7)} />
      </div>
      <div style={{ display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 128, lineHeight: 0.95 }}>{POST.portada.titulo}</div>
        <Subrayado ancho={520} color={A.acento} semilla={3} />
        <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 48, marginTop: 24 }}>{POST.portada.texto}</div>
      </div>
    </div>
  ),
  contenido: () => (
    <div style={{ ...baseA, justifyContent: "space-between" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div style={{ display: "flex", position: "relative", width: 200, height: 200, alignItems: "center", justifyContent: "center" }}>
          <div style={{ position: "absolute", top: 0, left: 0, display: "flex" }}>
            <Trazo ancho={200} alto={200} vista="0 0 200 200" figuras={[gen.circle(100, 100, 170, { stroke: A.acento, strokeWidth: 6, roughness: 2.2, seed: 11 })]} />
          </div>
          <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 140, color: A.tinta }}>{POST.contenido.n}</div>
        </div>
        <Trazo ancho={380} alto={360} vista="0 0 440 420" figuras={perro(A.tinta, undefined, 21)} />
      </div>
      <div style={{ display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", position: "relative" }}>
          <div style={{ position: "absolute", left: -12, top: 62, width: 560, height: 34, background: "rgba(244,178,62,0.6)", transform: "rotate(-1.2deg)" }} />
          <div style={{ display: "flex", fontFamily: "Nunito", fontWeight: 800, fontSize: 92, lineHeight: 1.05 }}>{POST.contenido.titulo}</div>
        </div>
        <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 54, lineHeight: 1.4, marginTop: 36 }}>{POST.contenido.texto}</div>
        <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 54, color: A.acento, marginTop: 40, transform: "rotate(-2deg)" }}>ojo: cada raza la lleva distinto</div>
      </div>
    </div>
  ),
  cierre: () => (
    <div style={{ ...baseA, background: A.tinta, color: A.papel, justifyContent: "center" }}>
      <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 150, lineHeight: 0.95 }}>{POST.cierre.titulo}</div>
      <Subrayado ancho={600} color={A.marcador} semilla={5} />
      <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 56, lineHeight: 1.4, marginTop: 40 }}>{POST.cierre.texto}</div>
      <div style={{ display: "flex", position: "absolute", right: 80, bottom: 80 }}>
        <Trazo ancho={300} alto={290} vista="0 0 440 420" figuras={perro(A.papel, undefined, 33)} />
      </div>
    </div>
  ),
};

// B. Editorial cálido: serif grande, bloques de color y grano de imprenta.
const B = { terracota: "#D9653B", crema: "#F6EEDF", cafe: "#2E1F17", mostaza: "#E9B44C" };
const baseB = { display: "flex", flexDirection: "column" as const, width: W, height: H, padding: 88, boxSizing: "border-box" as const, position: "relative" as const };
const Etiqueta = ({ texto, color }: { texto: string; color: string }) => (
  <div style={{ display: "flex", fontFamily: "Nunito", fontWeight: 800, fontSize: 30, letterSpacing: 6, color }}>{texto}</div>
);
const estiloB = {
  portada: () => (
    <div style={{ ...baseB, background: B.terracota, color: B.crema, justifyContent: "space-between" }}>
      <Etiqueta texto="LENGUAJE CORPORAL" color={B.crema} />
      <div style={{ display: "flex", fontFamily: "Fraunces", fontWeight: 900, fontSize: 150, lineHeight: 0.92, letterSpacing: -4 }}>{POST.portada.titulo}</div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
        <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 44, width: 520 }}>{POST.portada.texto}</div>
        <Trazo ancho={300} alto={290} vista="0 0 440 420" figuras={perro(B.cafe, B.mostaza, 7)} />
      </div>
    </div>
  ),
  contenido: () => (
    <div style={{ ...baseB, background: B.crema, color: B.cafe, justifyContent: "space-between" }}>
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <Etiqueta texto="01 / 04" color={B.terracota} />
        <Etiqueta texto="PELUDOS" color={B.cafe} />
      </div>
      <div style={{ display: "flex", background: B.terracota, height: 420, alignItems: "center", justifyContent: "center", borderRadius: 4 }}>
        <Trazo ancho={420} alto={400} vista="0 0 440 420" figuras={perro(B.cafe, B.crema, 21)} />
      </div>
      <div style={{ display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", fontFamily: "Fraunces", fontWeight: 900, fontSize: 96, lineHeight: 1, letterSpacing: -2 }}>{POST.contenido.titulo}</div>
        <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 50, lineHeight: 1.4, marginTop: 28 }}>{POST.contenido.texto}</div>
      </div>
    </div>
  ),
  cierre: () => (
    <div style={{ ...baseB, background: B.cafe, color: B.crema, justifyContent: "space-between" }}>
      <Etiqueta texto="TU TURNO" color={B.mostaza} />
      <div style={{ display: "flex", flexDirection: "column" }}>
        <div style={{ display: "flex", fontFamily: "Fraunces", fontWeight: 900, fontSize: 140, lineHeight: 0.95, letterSpacing: -3 }}>{POST.cierre.titulo}</div>
        <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 54, lineHeight: 1.4, marginTop: 36 }}>{POST.cierre.texto}</div>
      </div>
      <div style={{ display: "flex", fontFamily: "Fraunces", fontWeight: 600, fontSize: 40, color: B.mostaza }}>@peludos</div>
    </div>
  ),
};

// C. Foto real anotada a mano. El recuadro gris es donde va la foto (tuya o de un banco con licencia).
const baseC = { display: "flex", flexDirection: "column" as const, width: W, height: H, background: "#FFFDF8", color: A.tinta, boxSizing: "border-box" as const, position: "relative" as const };
function Foto({ alto, nota, flecha }: { alto: number; nota: string; flecha: boolean }) {
  return (
    <div style={{ display: "flex", position: "relative", width: W, height: alto, background: "#B9B2A6", alignItems: "center", justifyContent: "center" }}>
      <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 40, color: "#6B655C" }}>[ foto real del perro ]</div>
      {flecha && (
        <div style={{ display: "flex", position: "absolute", left: 90, top: alto - 330 }}>
          <Trazo ancho={420} alto={300} vista="0 0 420 300" figuras={[
            gen.ellipse(120, 200, 200, 150, { stroke: "#FFFFFF", strokeWidth: 7, roughness: 2.2, seed: 4 }),
            gen.path("M230 170 C290 110 330 90 380 80", { stroke: "#FFFFFF", strokeWidth: 7, roughness: 1.8, seed: 4 }),
            gen.path("M352 62 L382 80 L356 104", { stroke: "#FFFFFF", strokeWidth: 7, roughness: 1.4, seed: 4 }),
          ]} />
        </div>
      )}
      <div style={{ display: "flex", position: "absolute", right: 70, top: alto - 380, fontFamily: "Caveat", fontSize: 72, color: "#FFFFFF", transform: "rotate(-5deg)" }}>{nota}</div>
    </div>
  );
}
const estiloC = {
  portada: () => (
    <div style={baseC}>
      <Foto alto={820} nota="esta cola dice mucho" flecha={true} />
      <div style={{ display: "flex", flexDirection: "column", padding: "56px 88px" }}>
        <div style={{ display: "flex", fontFamily: "Nunito", fontWeight: 800, fontSize: 92, lineHeight: 1.02, letterSpacing: -2 }}>{POST.portada.titulo}</div>
        <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 58, color: A.acento, marginTop: 16 }}>{POST.portada.texto}</div>
      </div>
    </div>
  ),
  contenido: () => (
    <div style={baseC}>
      <Foto alto={760} nota="floja = cómodo" flecha={true} />
      <div style={{ display: "flex", flexDirection: "column", padding: "56px 88px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
          <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 96, color: A.acento }}>1.</div>
          <div style={{ display: "flex", fontFamily: "Nunito", fontWeight: 800, fontSize: 76, letterSpacing: -1 }}>{POST.contenido.titulo}</div>
        </div>
        <div style={{ display: "flex", fontFamily: "Nunito", fontSize: 50, lineHeight: 1.4, marginTop: 16 }}>{POST.contenido.texto}</div>
      </div>
    </div>
  ),
  cierre: () => (
    <div style={{ ...baseC, background: A.acento, color: "#FFFDF8", padding: 96, justifyContent: "center" }}>
      <div style={{ display: "flex", fontFamily: "Nunito", fontWeight: 800, fontSize: 120, lineHeight: 1, letterSpacing: -3 }}>{POST.cierre.titulo}</div>
      <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 72, marginTop: 36 }}>{POST.cierre.texto}</div>
    </div>
  ),
};

const salida = process.argv[2];
const estilos = { a: [estiloA, 10], b: [estiloB, 22], c: [estiloC, 8] } as const;
for (const [letra, [estilo, denso]] of Object.entries(estilos)) {
  const ruido = await grano(denso as number);
  for (const tipo of ["portada", "contenido", "cierre"] as const) {
    const svg = await satori((estilo as any)[tipo](), { width: W, height: H, fonts: FUENTES });
    const img = await sharp(Buffer.from(svg)).composite([{ input: ruido, blend: "soft-light" }]).jpeg({ quality: 92 }).toBuffer();
    writeFileSync(`${salida}/${letra}-${tipo}.jpg`, img);
  }
}
