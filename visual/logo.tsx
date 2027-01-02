// Foto de perfil de la cuenta en estilo Cuaderno: el perro y el gato juntos, de frente, dentro del círculo que recorta Instagram.
// Uso: npx tsx logo.tsx <carpeta>  → escribe perfil-<variante>.png (1080x1080) por cada variante.
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { join } from "node:path";
import roughjs from "roughjs";
import satori from "satori";
import sharp from "sharp";
import { cabezaGato, cabezaPerro, Trazo, type Dibujo, type Tinta } from "./dibujos.js";

const gen = ((roughjs as any).default ?? roughjs).generator();
const LADO = 1080;
const carpeta = process.argv[2];
if (!carpeta) throw new Error("Uso: npx tsx logo.tsx <carpeta>");

type Variante = { nombre: string; papel: string; acento: string; marcador: string; fondo: "mancha" | "lleno"; texto?: boolean };
const TINTA = "#2A221C";
// Colores de las paletas de nichos/peludos-es.yaml.
const VARIANTES: Variante[] = [
  { nombre: "naranja", papel: "#FBF5E9", acento: "#E8743B", marcador: "#F4B23E", fondo: "mancha" },
  { nombre: "menta", papel: "#F2F5EC", acento: "#2F8F6F", marcador: "#F2C14E", fondo: "mancha" },
  { nombre: "naranja-lleno", papel: "#F4B23E", acento: "#E8743B", marcador: "#FBF5E9", fondo: "lleno" },
  { nombre: "con-nombre", papel: "#FBF5E9", acento: "#E8743B", marcador: "#F4B23E", fondo: "mancha", texto: true },
];

function retrato(v: Variante, semilla: number): Dibujo {
  const t: Tinta = { tinta: TINTA, acento: v.acento, papel: v.fondo === "lleno" ? v.marcador : v.papel, semilla };
  // El gato queda atrás a la izquierda y el perro adelante: la cabeza del perro tapa el borde del gato.
  return { vista: [1000, 820], figuras: [...cabezaGato(t, 330, 430, 440), ...cabezaPerro({ ...t, semilla: semilla + 7 }, 675, 470, 460)] };
}

function mancha(color: string, semilla: number): Dibujo {
  return { vista: [1000, 1000], figuras: [gen.circle(500, 500, 860, { stroke: color, strokeWidth: 8, roughness: 2.4, fill: color, fillStyle: "hachure", hachureGap: 16, fillWeight: 5, hachureAngle: -38, seed: semilla })] };
}

const require = createRequire(import.meta.url);
const caveat = await readFile(require.resolve("@fontsource/caveat/files/caveat-latin-700-normal.woff"));

for (const v of VARIANTES) {
  const escala = v.texto ? 0.7 : 0.86;
  const svg = await satori(
    <div style={{ display: "flex", width: LADO, height: LADO, background: v.papel, alignItems: "center", justifyContent: "center", position: "relative" }}>
      {v.fondo === "mancha" && (
        <div style={{ display: "flex", position: "absolute", left: 0, top: 0 }}><Trazo dibujo={mancha(v.marcador, 11)} ancho={LADO} /></div>
      )}
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", position: "absolute", left: 0, top: v.texto ? 0 : 20, width: LADO, height: LADO }}>
        <Trazo dibujo={retrato(v, 5)} ancho={LADO * escala} />
        {v.texto && <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 150, color: TINTA, marginTop: -30 }}>peludos</div>}
      </div>
    </div>,
    { width: LADO, height: LADO, fonts: [{ name: "Caveat", data: caveat, weight: 700 }] },
  );
  // Grano de papel suave, igual que en los carruseles.
  const ruido = Buffer.alloc(LADO * LADO * 4);
  for (let i = 0; i < LADO * LADO; i++) {
    ruido.fill(Math.floor(Math.random() * 256), i * 4, i * 4 + 3);
    ruido[i * 4 + 3] = 12;
  }
  const grano = await sharp(ruido, { raw: { width: LADO, height: LADO, channels: 4 } }).png().toBuffer();
  await sharp(Buffer.from(svg)).composite([{ input: grano, blend: "soft-light" }]).png().toFile(join(carpeta, `perfil-${v.nombre}.png`));
}
