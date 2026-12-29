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
const fuente = (familia: string, peso: number) =>
  readFile(require.resolve(`@fontsource/${familia}/files/${familia}-latin-${peso}-normal.woff`));

const fonts = [
  { name: "Nunito", data: await fuente("nunito", 400), weight: 400 as const },
  { name: "Nunito", data: await fuente("nunito", 800), weight: 800 as const },
  { name: "Caveat", data: await fuente("caveat", 700), weight: 700 as const },
];

// Grano de papel: ruido suave que se mezcla encima, para que no se vea como un vector plano.
const ruido = Buffer.alloc(ANCHO * ALTO * 4);
for (let i = 0; i < ANCHO * ALTO; i++) {
  ruido.fill(Math.floor(Math.random() * 256), i * 4, i * 4 + 3);
  ruido[i * 4 + 3] = 12;
}
const grano = await sharp(ruido, { raw: { width: ANCHO, height: ALTO, channels: 4 } }).png().toBuffer();

for (const [i, slide] of guion.slides.entries()) {
  const svg = await satori(
    <SlideVista slide={slide} indice={i} total={guion.slides.length} animal={guion.animal} estilo={estilo} />,
    { width: ANCHO, height: ALTO, fonts },
  );
  await sharp(Buffer.from(svg))
    .composite([{ input: grano, blend: "soft-light" }])
    .jpeg({ quality: 92, chromaSubsampling: "4:4:4" })
    .toFile(join(carpeta, `slide-${i + 1}.jpg`));
}
