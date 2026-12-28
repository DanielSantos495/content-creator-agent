// Lee {guion, estilo} por stdin y escribe slide-N.jpg (1080x1350) en la carpeta indicada.
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { join } from "node:path";
import { text } from "node:stream/consumers";
import satori from "satori";
import sharp from "sharp";
import { ALTO, ANCHO, SlideVista, type Entrada } from "./plantilla.js";

const carpeta = process.argv[2];
if (!carpeta) throw new Error("Uso: npm run render -- <carpeta> < entrada.json");

const { guion, estilo } = JSON.parse(await text(process.stdin)) as Entrada;

const require = createRequire(import.meta.url);
const fuente = (peso: number) =>
  readFile(require.resolve(`@fontsource/inter/files/inter-latin-${peso}-normal.woff`));

const fonts = [
  { name: "Inter", data: await fuente(400), weight: 400 as const },
  { name: "Inter", data: await fuente(800), weight: 800 as const },
];

for (const [i, slide] of guion.slides.entries()) {
  const svg = await satori(
    <SlideVista slide={slide} indice={i} total={guion.slides.length} animal={guion.animal} estilo={estilo} />,
    { width: ANCHO, height: ALTO, fonts },
  );
  await sharp(Buffer.from(svg))
    .jpeg({ quality: 92, chromaSubsampling: "4:4:4" })
    .toFile(join(carpeta, `slide-${i + 1}.jpg`));
}
