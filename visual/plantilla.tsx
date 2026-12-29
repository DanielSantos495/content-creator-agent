// Plantilla "cuaderno": papel con grano, dibujos a tinta, títulos a mano y resaltador.
// Satori solo soporta flexbox y un subconjunto de CSS.
import { circulo, gato, huella, objeto, perro, POSES_GATO, POSES_PERRO, subrayado, suelo, Trazo, type Cola, type Tinta } from "./dibujos.js";

export const ANCHO = 1080;
export const ALTO = 1350;
const MARGEN = 96;
const UTIL = ALTO - 2 * MARGEN;

export type Animal = "perro" | "gato" | "ambos";
// Lo que el Creador pide dibujar en un slide. Si falta, se elige una pose distinta por slide.
export type PedidoDibujo = { animal?: "perro" | "gato" | null; pose?: string | null; cola?: Cola | null; objeto?: string | null };
export type Slide = { tipo: "portada" | "contenido" | "cierre" | "unico"; titulo: string; texto: string; dibujo?: PedidoDibujo | null };
// paleta: papel, tinta, acento, marcador
export type Estilo = { paleta: [string, string, string, string] };
export type Entrada = { guion: { animal: Animal; slides: Slide[] }; estilo: Estilo };

const tamano = (titulo: string, base: number) => (titulo.length > 42 ? base * 0.78 : titulo.length > 26 ? base * 0.88 : base);
const giro = (indice: number) => `rotate(${[-1.2, 0.8, -0.6, 1][indice % 4]}deg)`;

// Alto aproximado del bloque de texto, para darle a la escena todo el espacio que sobra.
function altoTexto(titulo: string, texto: string, base: number) {
  const t = tamano(titulo, base);
  const lineasTitulo = Math.ceil((titulo.length * t * 0.56) / (ANCHO - 2 * MARGEN));
  const lineasTexto = texto ? Math.ceil((texto.length * 52 * 0.5) / (ANCHO - 2 * MARGEN)) : 0;
  return lineasTitulo * t * 1.06 + 40 + (texto ? 28 + lineasTexto * 73 : 0);
}

function Escena({ animal, pedido, indice, alto, ancho, t, conSuelo = true }: {
  animal: Animal; pedido?: PedidoDibujo | null; indice: number; alto: number; ancho: number; t: Tinta; conSuelo?: boolean;
}) {
  const especie = pedido?.animal ?? (animal === "ambos" ? (indice % 2 ? "gato" : "perro") : animal);
  const poses = especie === "gato" ? POSES_GATO : POSES_PERRO;
  const pose = pedido?.pose && (poses as readonly string[]).includes(pedido.pose) ? pedido.pose : poses[indice % poses.length];
  const figura = especie === "gato" ? gato(pose, t, pedido?.cola ?? undefined) : perro(pose, t, pedido?.cola ?? undefined);
  const encima = !!pedido?.objeto && ["cama", "cobija"].includes(pedido.objeto) && ["echado", "durmiendo"].includes(pose);
  const obj = pedido?.objeto ? objeto(pedido.objeto, { ...t, semilla: t.semilla + 3, relleno: undefined }) : null;
  const altoFigura = alto - (conSuelo ? 30 : 0);
  // El animal no puede pasar del ancho disponible, dejando lugar al objeto.
  const [w, h] = figura.vista;
  const maxAncho = obj && !encima ? ancho * 0.66 : ancho;
  if (encima && obj) {
    // El animal acostado sobre la cama: la cama abajo, más ancha que él, y el animal hundido en ella.
    const [bw, bh] = obj.vista;
    const anchoAnimal = Math.min(maxAncho / 1.2, (altoFigura * 0.78 * w) / h);
    const altoA = (anchoAnimal * h) / w;
    const anchoCama = anchoAnimal * 1.25;
    const altoCama = (anchoCama * bh) / bw;
    return (
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: ancho }}>
        <div style={{ display: "flex", position: "relative", justifyContent: "center", alignItems: "flex-end", width: anchoCama, height: altoFigura }}>
          <div style={{ display: "flex", position: "absolute", bottom: 0, left: 0 }}><Trazo dibujo={obj} ancho={anchoCama} /></div>
          <div style={{ display: "flex", position: "absolute", bottom: altoCama * 0.42, left: (anchoCama - anchoAnimal) / 2 }}>
            <Trazo dibujo={figura} alto={altoA} />
          </div>
        </div>
        {conSuelo && <Trazo dibujo={suelo(t.tinta, Math.min(ancho, 760), t.semilla)} ancho={Math.min(ancho, 760)} />}
      </div>
    );
  }
  const altoAnimal = Math.min(altoFigura, (maxAncho * h) / w);
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: ancho }}>
      <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "center", gap: 24, height: altoFigura }}>
        <Trazo dibujo={figura} alto={altoAnimal} />
        {obj && <Trazo dibujo={obj} alto={Math.min(altoAnimal * 0.55, 300)} />}
      </div>
      {conSuelo && <Trazo dibujo={suelo(t.tinta, Math.min(ancho, 760), t.semilla)} ancho={Math.min(ancho, 760)} />}
    </div>
  );
}

function Cinta({ indice, color }: { indice: number; color: string }) {
  const izquierda = [420, 120, 700, 300][indice % 4];
  return <div style={{ position: "absolute", top: 36, left: izquierda, width: 230, height: 60, background: color, opacity: 0.55, transform: `rotate(${indice % 2 ? 5 : -4}deg)` }} />;
}

export function SlideVista({ slide, indice, total, animal, estilo }: {
  slide: Slide; indice: number; total: number; animal: Animal; estilo: Estilo;
}) {
  const [papel, tinta, acento, marcador] = estilo.paleta;
  const t: Tinta = { tinta, acento, papel, semilla: 11 + indice * 7 };
  const base = {
    display: "flex", flexDirection: "column" as const, position: "relative" as const, boxSizing: "border-box" as const,
    width: ANCHO, height: ALTO, padding: MARGEN, background: papel, color: tinta, fontFamily: "Nunito",
  };
  const Texto = ({ color = tinta }: { color?: string }) =>
    slide.texto ? <div style={{ display: "flex", fontSize: 52, lineHeight: 1.4, color }}>{slide.texto}</div> : null;

  if (slide.tipo === "portada") {
    const alto = Math.min(620, UTIL - altoTexto(slide.titulo, slide.texto, 132) - 80);
    const escena = animal === "ambos" && !slide.dibujo ? (
      <div style={{ display: "flex", alignItems: "flex-end", gap: 10 }}>
        <Escena animal="perro" indice={0} alto={alto} ancho={430} t={{ ...t, relleno: marcador }} conSuelo={false} />
        <Escena animal="gato" indice={0} alto={alto} ancho={430} t={{ ...t, relleno: marcador, semilla: 9 }} conSuelo={false} />
      </div>
    ) : (
      <Escena animal={animal} pedido={slide.dibujo} indice={0} alto={alto} ancho={ANCHO - 2 * MARGEN} t={{ ...t, relleno: marcador }} />
    );
    return (
      <div style={{ ...base, justifyContent: "space-between" }}>
        <Cinta indice={indice} color={marcador} />
        <div style={{ display: "flex", justifyContent: "center", marginTop: 40 }}>{escena}</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", fontFamily: "Caveat", fontSize: tamano(slide.titulo, 132), lineHeight: 0.95, transform: giro(indice) }}>{slide.titulo}</div>
          <Trazo dibujo={subrayado(acento, 520, 3)} ancho={520} />
          <Texto />
        </div>
      </div>
    );
  }

  if (slide.tipo === "cierre") {
    return (
      <div style={{ ...base, background: tinta, color: papel, justifyContent: "center", gap: 12 }}>
        <div style={{ display: "flex", fontFamily: "Caveat", fontSize: tamano(slide.titulo, 150), lineHeight: 0.95, transform: giro(indice) }}>{slide.titulo}</div>
        <Trazo dibujo={subrayado(marcador, 600, 5)} ancho={600} />
        <div style={{ display: "flex", marginTop: 28 }}><Texto color={papel} /></div>
        <div style={{ display: "flex", position: "absolute", right: 70, bottom: 70 }}>
          <Escena animal={animal} pedido={slide.dibujo} indice={indice} alto={300} ancho={420} t={{ ...t, tinta: papel, papel: tinta }} conSuelo={false} />
        </div>
        <div style={{ display: "flex", position: "absolute", left: MARGEN, bottom: 90 }}>
          <Trazo dibujo={huella({ ...t, acento: marcador })} ancho={90} />
        </div>
      </div>
    );
  }

  const unico = slide.tipo === "unico";
  const alto = Math.max(280, Math.min(640, UTIL - altoTexto(slide.titulo, slide.texto, 92) - 60));
  return (
    <div style={{ ...base, justifyContent: "space-between" }}>
      {unico && <Cinta indice={indice + 1} color={marcador} />}
      <div style={{ display: "flex", position: "relative", justifyContent: "center", height: alto, marginTop: unico ? 30 : 0 }}>
        <Escena animal={animal} pedido={slide.dibujo} indice={indice} alto={alto} ancho={unico ? 820 : 700} t={unico ? { ...t, relleno: marcador } : t} />
        {!unico && (
          <div style={{ display: "flex", position: "absolute", left: -20, top: -20, width: 150, height: 150, alignItems: "center", justifyContent: "center" }}>
            <div style={{ display: "flex", position: "absolute", top: 0, left: 0 }}><Trazo dibujo={circulo(acento, 11 + indice)} ancho={150} /></div>
            <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 104 }}>{indice}</div>
          </div>
        )}
        {unico && <div style={{ display: "flex", position: "absolute", right: -10, top: -10 }}><Trazo dibujo={huella(t)} ancho={100} /></div>}
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 28 }}>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontWeight: 800, fontSize: tamano(slide.titulo, 92), lineHeight: 1.06, letterSpacing: -1 }}>{slide.titulo}</div>
          <Trazo dibujo={subrayado(marcador, 420, 20 + indice, 18)} ancho={420} />
        </div>
        <Texto />
      </div>
      {!unico && (
        <div style={{ display: "flex", position: "absolute", right: MARGEN, bottom: 50, fontFamily: "Caveat", fontSize: 44, color: acento }}>
          {indice + 1}/{total}
        </div>
      )}
    </div>
  );
}
