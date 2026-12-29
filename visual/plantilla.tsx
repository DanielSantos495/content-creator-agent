// Plantilla "cuaderno": papel con grano, dibujos a tinta, títulos a mano y resaltador.
// Satori solo soporta flexbox y un subconjunto de CSS.
import { circulo, gatoEchado, gatoSentado, huella, perroEchado, perroSentado, subrayado, Trazo, type Dibujo } from "./dibujos.js";

export const ANCHO = 1080;
export const ALTO = 1350;
const MARGEN = 96;

export type Animal = "perro" | "gato" | "ambos";
export type Slide = { tipo: "portada" | "contenido" | "cierre" | "unico"; titulo: string; texto: string };
// paleta: papel, tinta, acento, marcador
export type Estilo = { paleta: [string, string, string, string] };
export type Entrada = { guion: { animal: Animal; slides: Slide[] }; estilo: Estilo };

const POSES = {
  perro: [perroSentado, perroEchado],
  gato: [gatoSentado, gatoEchado],
};

// Elige pose y semilla según el slide, para que cada uno tenga un dibujo distinto.
function dibujo(animal: Animal, indice: number, tinta: string, relleno?: string): Dibujo {
  const especie = animal === "ambos" ? (indice % 2 ? "gato" : "perro") : animal;
  const poses = POSES[especie];
  return poses[indice % poses.length](tinta, 11 + indice * 7, relleno);
}

// Los títulos a mano bajan de tamaño cuando son largos.
const tamano = (titulo: string, base: number) => (titulo.length > 42 ? base * 0.78 : titulo.length > 26 ? base * 0.88 : base);
const giro = (indice: number) => `rotate(${[-1.2, 0.8, -0.6, 1][indice % 4]}deg)`;

function Cinta({ indice, color }: { indice: number; color: string }) {
  const izquierda = [420, 120, 700, 300][indice % 4];
  return <div style={{ position: "absolute", top: 36, left: izquierda, width: 230, height: 60, background: color, opacity: 0.55, transform: `rotate(${indice % 2 ? 5 : -4}deg)` }} />;
}

export function SlideVista({ slide, indice, total, animal, estilo }: {
  slide: Slide; indice: number; total: number; animal: Animal; estilo: Estilo;
}) {
  const [papel, tinta, acento, marcador] = estilo.paleta;
  const base = {
    display: "flex", flexDirection: "column" as const, position: "relative" as const, boxSizing: "border-box" as const,
    width: ANCHO, height: ALTO, padding: MARGEN, background: papel, color: tinta, fontFamily: "Nunito",
  };
  const Texto = ({ color = tinta }: { color?: string }) =>
    slide.texto ? <div style={{ display: "flex", fontSize: 52, lineHeight: 1.4, color }}>{slide.texto}</div> : null;
  const Pagina = ({ color }: { color: string }) => (
    <div style={{ display: "flex", position: "absolute", right: MARGEN, bottom: 56, fontFamily: "Caveat", fontSize: 44, color }}>
      {indice + 1}/{total}
    </div>
  );

  if (slide.tipo === "portada") {
    const figura = animal === "ambos" ? (
      <div style={{ display: "flex", alignItems: "flex-end", gap: 20 }}>
        <Trazo dibujo={perroSentado(tinta, 7, marcador)} ancho={420} />
        <Trazo dibujo={gatoSentado(tinta, 9, acento)} ancho={360} />
      </div>
    ) : (
      <Trazo dibujo={dibujo(animal, 0, tinta, marcador)} ancho={560} />
    );
    return (
      <div style={{ ...base, justifyContent: "space-between" }}>
        <Cinta indice={indice} color={marcador} />
        <div style={{ display: "flex", justifyContent: "center", marginTop: 60 }}>{figura}</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", fontFamily: "Caveat", fontSize: tamano(slide.titulo, 132), lineHeight: 0.95, transform: giro(indice) }}>
            {slide.titulo}
          </div>
          <Trazo dibujo={subrayado(acento, 520, 3)} ancho={520} />
          <Texto />
        </div>
      </div>
    );
  }

  if (slide.tipo === "cierre") {
    return (
      <div style={{ ...base, background: tinta, color: papel, justifyContent: "center", gap: 12 }}>
        <div style={{ display: "flex", fontFamily: "Caveat", fontSize: tamano(slide.titulo, 150), lineHeight: 0.95, transform: giro(indice) }}>
          {slide.titulo}
        </div>
        <Trazo dibujo={subrayado(marcador, 600, 5)} ancho={600} />
        <div style={{ display: "flex", marginTop: 28 }}><Texto color={papel} /></div>
        <div style={{ display: "flex", position: "absolute", right: 80, bottom: 80 }}>
          <Trazo dibujo={dibujo(animal, indice, papel)} ancho={300} />
        </div>
        <div style={{ display: "flex", position: "absolute", left: MARGEN, bottom: 90 }}>
          <Trazo dibujo={huella(marcador, 4)} ancho={90} />
        </div>
      </div>
    );
  }

  const unico = slide.tipo === "unico";
  return (
    <div style={{ ...base, justifyContent: "space-between" }}>
      {unico && <Cinta indice={indice + 1} color={marcador} />}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        {unico ? (
          <Trazo dibujo={dibujo(animal, 0, tinta, marcador)} ancho={460} />
        ) : (
          <div style={{ display: "flex", position: "relative", width: 200, height: 200, alignItems: "center", justifyContent: "center" }}>
            <div style={{ display: "flex", position: "absolute", top: 0, left: 0 }}>
              <Trazo dibujo={circulo(acento, 11 + indice)} ancho={200} />
            </div>
            <div style={{ display: "flex", fontFamily: "Caveat", fontSize: 140 }}>{indice}</div>
          </div>
        )}
        {unico ? (
          <Trazo dibujo={huella(acento, 8)} ancho={110} />
        ) : (
          <Trazo dibujo={dibujo(animal, indice, tinta)} ancho={400} />
        )}
      </div>
      <div style={{ display: "flex", flexDirection: "column", gap: 28, marginBottom: unico ? 0 : 24 }}>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontWeight: 800, fontSize: tamano(slide.titulo, 92), lineHeight: 1.06, letterSpacing: -1 }}>{slide.titulo}</div>
          <Trazo dibujo={subrayado(marcador, 420, 20 + indice, 18)} ancho={420} />
        </div>
        <Texto />
      </div>
      {!unico && <Pagina color={acento} />}
    </div>
  );
}
