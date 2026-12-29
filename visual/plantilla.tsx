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
// paleta: papel, tinta, acento, marcador. papel y composicion cambian de un post a otro (ver creador/diseno.py).
export type Composicion = "clasica" | "invertida" | "centro" | "nota";
export type Estilo = { paleta: [string, string, string, string]; papel?: "liso" | "rayado" | "cuadriculado"; composicion?: Composicion };
export type Entrada = { guion: { animal: Animal; slides: Slide[] }; estilo: Estilo };

const tamano = (titulo: string, base: number) => (titulo.length > 42 ? base * 0.78 : titulo.length > 26 ? base * 0.88 : base);
const giro = (indice: number) => `rotate(${[-1.2, 0.8, -0.6, 1][indice % 4]}deg)`;

// Alto aproximado del bloque de texto, para darle a la escena todo el espacio que sobra.
function altoTexto(titulo: string, texto: string, base: number, ancho = ANCHO - 2 * MARGEN, aMano = false) {
  const t = tamano(titulo, base);
  const lineasTitulo = Math.ceil((titulo.length * t * (aMano ? 0.4 : 0.56)) / ancho);
  const lineasTexto = texto ? Math.ceil((texto.length * 52 * 0.5) / ancho) : 0;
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

// Fondo de hoja: liso, rayado (con margen) o cuadriculado. Va primero para quedar detrás de todo.
function Papel({ tipo, tinta, acento }: { tipo?: Estilo["papel"]; tinta: string; acento: string }) {
  if (!tipo || tipo === "liso") return null;
  const lineas: any[] = [];
  if (tipo === "rayado") {
    for (let y = 170; y < ALTO - 40; y += 66) lineas.push(<div key={y} style={{ position: "absolute", left: 0, top: y, width: ANCHO, height: 2, background: tinta, opacity: 0.1 }} />);
    lineas.push(<div key="m" style={{ position: "absolute", left: 66, top: 0, width: 3, height: ALTO, background: acento, opacity: 0.3 }} />);
  } else {
    for (let x = 27; x < ANCHO; x += 54) lineas.push(<div key={`x${x}`} style={{ position: "absolute", left: x, top: 0, width: 2, height: ALTO, background: tinta, opacity: 0.07 }} />);
    for (let y = 27; y < ALTO; y += 54) lineas.push(<div key={`y${y}`} style={{ position: "absolute", left: 0, top: y, width: ANCHO, height: 2, background: tinta, opacity: 0.07 }} />);
  }
  return <div style={{ display: "flex", position: "absolute", left: 0, top: 0, width: ANCHO, height: ALTO }}>{lineas}</div>;
}

function Numero({ n, acento, tam = 150 }: { n: number; acento: string; tam?: number }) {
  return (
    <div style={{ display: "flex", position: "relative", width: tam, height: tam, alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
      <div style={{ display: "flex", position: "absolute", top: 0, left: 0 }}><Trazo dibujo={circulo(acento, 11 + n)} ancho={tam} /></div>
      <div style={{ display: "flex", fontFamily: "Caveat", fontSize: tam * 0.7 }}>{n}</div>
    </div>
  );
}

export function SlideVista({ slide, indice, total, animal, estilo }: {
  slide: Slide; indice: number; total: number; animal: Animal; estilo: Estilo;
}) {
  const [papel, tinta, acento, marcador] = estilo.paleta;
  const comp: Composicion = estilo.composicion ?? "clasica";
  const t: Tinta = { tinta, acento, papel, semilla: 11 + indice * 7 };
  const base = {
    display: "flex", flexDirection: "column" as const, position: "relative" as const, boxSizing: "border-box" as const,
    width: ANCHO, height: ALTO, padding: MARGEN, background: papel, color: tinta, fontFamily: "Nunito",
  };
  const fondo = <Papel tipo={estilo.papel} tinta={tinta} acento={acento} />;
  const Texto = ({ color = tinta }: { color?: string }) =>
    slide.texto ? <div style={{ display: "flex", fontSize: 52, lineHeight: 1.4, color }}>{slide.texto}</div> : null;
  // Nota adhesiva: el texto va sobre un papelito de color marcador, un poco torcido y con cinta.
  const Nota = ({ children, ancho = ANCHO - 2 * MARGEN }: { children: any; ancho?: number }) => (
    <div style={{ display: "flex", position: "relative", flexDirection: "column", width: ancho, padding: "48px 44px 40px", background: marcador, transform: `rotate(${indice % 2 ? 0.8 : -0.8}deg)`, boxShadow: "6px 8px 0 rgba(0,0,0,0.08)" }}>
      <div style={{ position: "absolute", top: -22, left: ancho / 2 - 90, width: 180, height: 44, background: papel, opacity: 0.7, transform: "rotate(-3deg)" }} />
      {children}
    </div>
  );

  if (slide.tipo === "portada") {
    const enNota = comp === "nota";
    const arriba = comp === "invertida" || comp === "centro";
    const alto = Math.min(620, UTIL - altoTexto(slide.titulo, slide.texto, 132, undefined, true) - (enNota ? 140 : 100));
    const escena = animal === "ambos" && !slide.dibujo ? (
      <div style={{ display: "flex", alignItems: "flex-end", gap: 10 }}>
        <Escena animal="perro" indice={0} alto={alto} ancho={430} t={{ ...t, relleno: marcador }} conSuelo={false} />
        <Escena animal="gato" indice={0} alto={alto} ancho={430} t={{ ...t, relleno: marcador, semilla: 9 }} conSuelo={false} />
      </div>
    ) : (
      <Escena animal={animal} pedido={slide.dibujo} indice={0} alto={alto} ancho={ANCHO - 2 * MARGEN} t={{ ...t, relleno: enNota ? acento : marcador }} />
    );
    const titulo = (
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={{ display: "flex", fontFamily: "Caveat", fontSize: tamano(slide.titulo, 132), lineHeight: 0.95, transform: giro(indice) }}>{slide.titulo}</div>
        <Trazo dibujo={subrayado(enNota ? tinta : acento, 520, 3)} ancho={520} />
        <Texto />
      </div>
    );
    return (
      <div style={{ ...base, justifyContent: "space-between" }}>
        {fondo}
        {!arriba && <Cinta indice={indice} color={marcador} />}
        {arriba && <div style={{ display: "flex", marginTop: 20 }}>{titulo}</div>}
        <div style={{ display: "flex", justifyContent: "center", marginTop: arriba ? 0 : 40 }}>{escena}</div>
        {!arriba && (enNota ? <Nota>{titulo}</Nota> : titulo)}
      </div>
    );
  }

  if (slide.tipo === "cierre") {
    const izquierda = comp === "invertida" || comp === "nota";
    return (
      <div style={{ ...base, background: tinta, color: papel, justifyContent: "flex-start", paddingTop: 150, gap: 12 }}>
        <div style={{ display: "flex", fontFamily: "Caveat", fontSize: tamano(slide.titulo, 150), lineHeight: 0.95, transform: giro(indice) }}>{slide.titulo}</div>
        <Trazo dibujo={subrayado(marcador, 600, 5)} ancho={600} />
        <div style={{ display: "flex", marginTop: 28 }}><Texto color={papel} /></div>
        <div style={{ display: "flex", position: "absolute", bottom: 60, ...(izquierda ? { left: 60 } : { right: 60 }) }}>
          {/* Sobre el fondo oscuro el dibujo va en una calcomanía de papel, con sus colores normales. */}
          <div style={{ display: "flex", position: "relative", alignItems: "center", justifyContent: "center", width: 330, height: 330, borderRadius: 165, background: papel, transform: `rotate(${izquierda ? -4 : 4}deg)` }}>
            <div style={{ position: "absolute", top: -14, left: 105, width: 120, height: 38, background: marcador, opacity: 0.8, transform: "rotate(-6deg)" }} />
            <Escena animal={animal} pedido={slide.dibujo} indice={indice} alto={220} ancho={275} t={t} conSuelo={false} />
          </div>
        </div>
        <div style={{ display: "flex", position: "absolute", bottom: 90, ...(izquierda ? { right: MARGEN } : { left: MARGEN }) }}>
          <Trazo dibujo={huella({ ...t, acento: marcador })} ancho={90} />
        </div>
      </div>
    );
  }

  const unico = slide.tipo === "unico";
  const tEscena = unico ? { ...t, relleno: marcador } : t;
  const Titulo = ({ conNumero = false }: { conNumero?: boolean }) => (
    <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
      {conNumero && !unico && <Numero n={indice} acento={acento} tam={120} />}
      <div style={{ display: "flex", flexDirection: "column", flexShrink: 1 }}>
        <div style={{ display: "flex", fontWeight: 800, fontSize: tamano(slide.titulo, 92), lineHeight: 1.06, letterSpacing: -1 }}>{slide.titulo}</div>
        <Trazo dibujo={subrayado(comp === "nota" ? acento : marcador, 420, 20 + indice, 18)} ancho={420} />
      </div>
    </div>
  );
  const pagina = !unico && (
    <div style={{ display: "flex", position: "absolute", right: MARGEN, bottom: 50, fontFamily: "Caveat", fontSize: 44, color: acento }}>
      {indice + 1}/{total}
    </div>
  );
  const marca = unico && <div style={{ display: "flex", position: "absolute", left: MARGEN, bottom: MARGEN }}><Trazo dibujo={huella(t)} ancho={100} /></div>;

  if (comp === "centro") {
    // Título arriba, el dibujo en el medio y el texto abajo.
    const alto = Math.max(260, Math.min(560, UTIL - altoTexto(slide.titulo, slide.texto, 92) - (unico ? 140 : 110)));
    return (
      <div style={{ ...base, justifyContent: "space-between" }}>
        {fondo}
        <div style={{ display: "flex", marginTop: unico ? 40 : 0 }}><Titulo conNumero /></div>
        <div style={{ display: "flex", position: "relative", justifyContent: "center" }}>
          <Escena animal={animal} pedido={slide.dibujo} indice={indice} alto={alto} ancho={760} t={tEscena} />
          {unico && <div style={{ display: "flex", position: "absolute", right: 0, top: 0 }}><Trazo dibujo={huella(t)} ancho={100} /></div>}
        </div>
        <div style={{ display: "flex", marginBottom: unico ? 0 : 30 }}><Texto /></div>
        {pagina}
      </div>
    );
  }

  if (comp === "invertida") {
    // Texto arriba y el dibujo abajo, parado sobre el suelo.
    const alto = Math.max(280, Math.min(600, UTIL - altoTexto(slide.titulo, slide.texto, 92) - (unico ? 120 : 100)));
    return (
      <div style={{ ...base, justifyContent: "space-between" }}>
        {fondo}{marca}
        <div style={{ display: "flex", flexDirection: "column", gap: 28, marginTop: unico ? 60 : 0 }}>
          <Titulo conNumero />
          <Texto />
        </div>
        <div style={{ display: "flex", justifyContent: "center", marginBottom: 30 }}>
          <Escena animal={animal} pedido={slide.dibujo} indice={indice} alto={alto} ancho={760} t={tEscena} />
        </div>
        {pagina}
      </div>
    );
  }

  const enNota = comp === "nota";
  const anchoNota = ANCHO - 2 * MARGEN;
  const alto = Math.max(280, Math.min(640, UTIL - altoTexto(slide.titulo, slide.texto, 92, enNota ? anchoNota - 88 : undefined) - (enNota ? 150 : 60)));
  const bloque = (
    <div style={{ display: "flex", flexDirection: "column", gap: 28 }}>
      <Titulo />
      <Texto />
    </div>
  );
  return (
    <div style={{ ...base, justifyContent: "space-between" }}>
      {fondo}
      {unico && <Cinta indice={indice + 1} color={marcador} />}
      <div style={{ display: "flex", position: "relative", justifyContent: "center", height: alto, marginTop: unico ? 30 : 0 }}>
        <Escena animal={animal} pedido={slide.dibujo} indice={indice} alto={alto} ancho={unico ? 820 : 700} t={tEscena} />
        {!unico && <div style={{ display: "flex", position: "absolute", left: -20, top: -20 }}><Numero n={indice} acento={acento} /></div>}
        {unico && <div style={{ display: "flex", position: "absolute", right: -10, top: -10 }}><Trazo dibujo={huella(t)} ancho={100} /></div>}
      </div>
      {enNota ? <Nota ancho={anchoNota}>{bloque}</Nota> : bloque}
      {pagina}
    </div>
  );
}
