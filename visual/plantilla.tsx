// Plantilla "peludos-calido". Satori solo soporta flexbox y un subconjunto de CSS.
export const ANCHO = 1080;
export const ALTO = 1350;
const MARGEN = 96;

export type Animal = "perro" | "gato" | "ambos";
export type Slide = { tipo: "portada" | "contenido" | "cierre" | "unico"; titulo: string; texto: string };
export type Estilo = { paleta: [string, string, string] };
export type Entrada = { guion: { animal: Animal; slides: Slide[] }; estilo: Estilo };

function Huella({ color, ancho }: { color: string; ancho: number }) {
  return (
    <svg width={ancho} height={ancho * 0.9} viewBox="0 0 100 90">
      <g fill={color}>
        <ellipse cx="12" cy="38" rx="10" ry="14" />
        <ellipse cx="36" cy="16" rx="11" ry="15" />
        <ellipse cx="64" cy="16" rx="11" ry="15" />
        <ellipse cx="88" cy="38" rx="10" ry="14" />
        <path d="M50 38 C68 38 82 58 80 72 C78 86 62 84 50 82 C38 84 22 86 20 72 C18 58 32 38 50 38 Z" />
      </g>
    </svg>
  );
}

type Tonos = { pelo: string; detalle: string; claro: string };

function Ojos({ detalle }: { detalle: string }) {
  return (
    <g>
      <circle cx="72" cy="104" r="9" fill={detalle} />
      <circle cx="128" cy="104" r="9" fill={detalle} />
      <circle cx="75" cy="101" r="3" fill="#FFFFFF" />
      <circle cx="131" cy="101" r="3" fill="#FFFFFF" />
    </g>
  );
}

function Perro({ ancho, pelo, detalle, claro }: Tonos & { ancho: number }) {
  return (
    <svg width={ancho} height={ancho} viewBox="0 0 200 200">
      <rect x="32" y="36" width="136" height="146" rx="66" fill={pelo} />
      <path d="M52 40 C22 34 6 62 8 104 C9 130 34 134 42 112 C50 90 50 66 66 46 Z" fill={detalle} />
      <path d="M148 40 C178 34 194 62 192 104 C191 130 166 134 158 112 C150 90 150 66 134 46 Z" fill={detalle} />
      <ellipse cx="100" cy="146" rx="40" ry="32" fill={claro} />
      <Ojos detalle={detalle} />
      <ellipse cx="100" cy="131" rx="14" ry="10" fill={detalle} />
      <path d="M100 141 V152 M80 152 Q90 164 100 152 Q110 164 120 152" stroke={detalle} strokeWidth="5" strokeLinecap="round" fill="none" />
    </svg>
  );
}

function Gato({ ancho, pelo, detalle, claro }: Tonos & { ancho: number }) {
  return (
    <svg width={ancho} height={ancho} viewBox="0 0 200 200">
      <path d="M30 100 L34 24 Q36 14 46 21 L88 50 H112 L154 21 Q164 14 166 24 L170 100 Z" fill={pelo} />
      <path d="M46 68 L48 40 L70 56 Z M154 68 L152 40 L130 56 Z" fill={claro} />
      <ellipse cx="100" cy="116" rx="76" ry="66" fill={pelo} />
      <ellipse cx="100" cy="143" rx="32" ry="23" fill={claro} />
      <Ojos detalle={detalle} />
      <path d="M91 127 H109 L100 137 Z" fill={detalle} stroke={detalle} strokeWidth="4" strokeLinejoin="round" />
      <path d="M100 138 V144 M84 145 Q92 155 100 145 Q108 155 116 145" stroke={detalle} strokeWidth="5" strokeLinecap="round" fill="none" />
      <path d="M52 130 L14 123 M52 142 L16 147 M148 130 L186 123 M148 142 L184 147" stroke={detalle} strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}

function Mascotas({ animal, ...tonos }: Tonos & { animal: Animal }) {
  if (animal === "perro") return <Perro ancho={520} {...tonos} />;
  if (animal === "gato") return <Gato ancho={520} {...tonos} />;
  return (
    <div style={{ display: "flex", gap: 32 }}>
      <Perro ancho={400} {...tonos} />
      <Gato ancho={400} {...tonos} />
    </div>
  );
}

// El título baja de tamaño cuando es largo, para que no se desborde.
const tamano = (titulo: string, base: number) => (titulo.length > 42 ? base * 0.8 : titulo.length > 26 ? base * 0.9 : base);

function Progreso({ indice, total, color }: { indice: number; total: number; color: string }) {
  return (
    <div style={{ display: "flex", gap: 14 }}>
      {Array.from({ length: total }, (_, i) => (
        <div
          key={i}
          style={{ width: i === indice ? 52 : 16, height: 16, borderRadius: 8, background: color, opacity: i === indice ? 1 : 0.3 }}
        />
      ))}
    </div>
  );
}

export function SlideVista({ slide, indice, total, animal, estilo }: {
  slide: Slide; indice: number; total: number; animal: Animal; estilo: Estilo;
}) {
  const [crema, acento, oscuro] = estilo.paleta;
  // En los slides de contenido acompaña una sola mascota; si el tema es de ambos, se turnan.
  const Acompanante = animal === "gato" || (animal === "ambos" && indice % 2 === 0) ? Gato : Perro;
  const esContenido = slide.tipo === "contenido";
  const esUnico = slide.tipo === "unico";
  const fondo = slide.tipo === "portada" ? acento : slide.tipo === "cierre" ? oscuro : crema;
  const tinta = slide.tipo === "cierre" ? crema : oscuro;

  return (
    <div
      style={{
        display: "flex", flexDirection: "column", justifyContent: "space-between",
        boxSizing: "border-box", width: ANCHO, height: ALTO, padding: MARGEN, background: fondo, color: tinta, fontFamily: "Inter",
      }}
    >
      {slide.tipo === "portada" && <Mascotas animal={animal} pelo={crema} detalle={oscuro} claro="#FFFFFF" />}
      {esContenido && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div style={{ display: "flex", fontSize: 400, fontWeight: 800, lineHeight: 0.85, letterSpacing: -16, color: acento }}>
            {indice}
          </div>
          <Acompanante ancho={260} pelo={acento} detalle={oscuro} claro={crema} />
        </div>
      )}
      {slide.tipo === "cierre" && <Huella color={acento} ancho={280} />}
      {esUnico && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          {animal === "ambos" ? (
            <div style={{ display: "flex", gap: 24 }}>
              <Perro ancho={300} pelo={acento} detalle={oscuro} claro="#FFFFFF" />
              <Gato ancho={300} pelo={acento} detalle={oscuro} claro="#FFFFFF" />
            </div>
          ) : (
            <Acompanante ancho={400} pelo={acento} detalle={oscuro} claro="#FFFFFF" />
          )}
          <Huella color={acento} ancho={120} />
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 36 }}>
        <div style={{ display: "flex", fontSize: tamano(slide.titulo, esContenido || esUnico ? 100 : 118), fontWeight: 800, lineHeight: 1.05, letterSpacing: -3 }}>
          {slide.titulo}
        </div>
        {slide.texto && <div style={{ display: "flex", fontSize: 54, lineHeight: 1.4 }}>{slide.texto}</div>}
        {!esUnico && (
          <div style={{ display: "flex", marginTop: 28 }}>
            <Progreso indice={indice} total={total} color={slide.tipo === "portada" ? oscuro : acento} />
          </div>
        )}
      </div>
    </div>
  );
}
