// Gráficos en SVG hechos a mano: marcas finas, ejes discretos, tooltip al pasar y tabla equivalente disponible.
import { useEffect, useRef, useState, type ReactNode } from "react";

/** Ancho real del contenedor, para dibujar en píxeles reales (texto legible en cualquier tamaño). */
function useAncho() {
  const ref = useRef<HTMLDivElement>(null);
  const [ancho, setAncho] = useState(720);
  useEffect(() => {
    if (!ref.current) return;
    const obs = new ResizeObserver(([e]) => setAncho(Math.max(280, Math.round(e.contentRect.width))));
    obs.observe(ref.current);
    return () => obs.disconnect();
  }, []);
  return [ref, ancho] as const;
}

function escala(max: number) {
  // Máximo "redondo" para el eje y tres líneas de rejilla.
  if (max <= 0) return { tope: 1, marcas: [0, 1] };
  const exp = Math.pow(10, Math.floor(Math.log10(max)));
  const paso = [1, 2, 2.5, 5, 10].map((m) => m * exp).find((p) => p * 3 >= max) ?? exp * 10;
  return { tope: paso * 3, marcas: [0, paso, paso * 2, paso * 3] };
}

interface Tip { x: string; y: string; contenido: ReactNode }

function useTip() {
  const [tip, setTip] = useState<Tip | null>(null);
  return { tip, setTip, nodo: tip && <div className="tooltip" style={{ left: tip.x, top: tip.y }}>{tip.contenido}</div> };
}

/** Barras apiladas por día (dos series como máximo), con etiquetas de fecha cada semana. */
export function BarrasDiarias<T extends { dia: string }>({
  datos, series, formato, etiquetaDia, alto = 200,
}: {
  datos: T[];
  series: { clave: keyof T; nombre: string; color: string }[];
  formato: (n: number) => string;
  etiquetaDia: (d: string) => string;
  alto?: number;
}) {
  const { setTip, nodo } = useTip();
  const [ref, ANCHO] = useAncho();
  const izq = 44, abajo = 22, arriba = 8;
  const total = (d: T) => series.reduce((s, se) => s + (Number(d[se.clave]) || 0), 0);
  const { tope, marcas } = escala(Math.max(...datos.map(total), 0));
  const ancho = (ANCHO - izq) / datos.length;
  const barra = Math.max(3, Math.min(18, ancho - 4));
  const y = (v: number) => arriba + (alto - arriba - abajo) * (1 - v / tope);
  const cadaCuanto = Math.ceil(datos.length / Math.max(2, Math.floor((ANCHO - izq) / 70)));

  return (
    <div className="grafico" ref={ref} onMouseLeave={() => setTip(null)}>
      {series.length > 1 && (
        <div className="leyenda">
          {series.map((s) => <span key={String(s.clave)}><i style={{ background: s.color }} />{s.nombre}</span>)}
        </div>
      )}
      <svg viewBox={`0 0 ${ANCHO} ${alto}`} role="img" aria-label={series.map((s) => s.nombre).join(" y ") + " por día"}>
        {marcas.map((m) => (
          <g key={m}>
            <line className={m === 0 ? "base" : "rejilla"} x1={izq} x2={ANCHO} y1={y(m)} y2={y(m)} />
            <text className="eje" x={izq - 8} y={y(m) + 4} textAnchor="end">{formato(m)}</text>
          </g>
        ))}
        {datos.map((d, i) => {
          const cx = izq + ancho * i + ancho / 2;
          let acumulado = 0;
          const tramos = series.map((s, k) => {
            const v = Number(d[s.clave]) || 0;
            const y1 = y(acumulado + v), y0 = y(acumulado);
            acumulado += v;
            if (v <= 0) return null;
            const ultimo = k === series.length - 1 || series.slice(k + 1).every((r) => !Number(d[r.clave]));
            const h = Math.max(0, y0 - y1 - (k > 0 ? 2 : 0));
            const r = ultimo ? Math.min(3, h / 2, barra / 2) : 0;
            const x0 = cx - barra / 2;
            // Solo las esquinas superiores del último tramo van redondeadas.
            const ruta = `M${x0},${y0 - (k > 0 ? 2 : 0)} V${y0 - h + r} Q${x0},${y0 - h} ${x0 + r},${y0 - h} H${x0 + barra - r} Q${x0 + barra},${y0 - h} ${x0 + barra},${y0 - h + r} V${y0 - (k > 0 ? 2 : 0)} Z`;
            return <path key={String(s.clave)} d={ruta} fill={s.color} />;
          });
          return (
            <g key={d.dia}>
              {tramos}
              {i % cadaCuanto === 0 && <text className="eje" x={cx} y={alto - 5} textAnchor="middle">{etiquetaDia(d.dia)}</text>}
              <rect
                x={izq + ancho * i} y={0} width={ancho} height={alto - abajo} fill="transparent"
                onMouseEnter={() => setTip({
                  x: `${(cx / ANCHO) * 100}%`, y: `${(y(total(d)) / alto) * 100}%`,
                  contenido: (
                    <>
                      <b>{etiquetaDia(d.dia)}</b>
                      {series.map((s) => <div key={String(s.clave)}>{s.nombre}: {formato(Number(d[s.clave]) || 0)}</div>)}
                    </>
                  ),
                })}
              />
            </g>
          );
        })}
      </svg>
      {nodo}
    </div>
  );
}

/** Un punto por post en el tiempo, con la mediana como referencia. */
export function PuntosTiempo<T>({
  datos, x, y, etiqueta, formatoY, etiquetaX, desde, hasta, alto = 180, alPulsar,
}: {
  datos: T[];
  x: (d: T) => number;
  y: (d: T) => number | null;
  etiqueta: (d: T) => ReactNode;
  formatoY: (n: number) => string;
  etiquetaX: (t: number) => string;
  desde: number;
  hasta: number;
  alto?: number;
  alPulsar?: (d: T) => void;
}) {
  const { setTip, nodo } = useTip();
  const [ref, ANCHO] = useAncho();
  const izq = 44, abajo = 22, arriba = 10;
  const validos = datos.filter((d) => y(d) != null);
  const valores = validos.map((d) => y(d)!).sort((a, b) => a - b);
  const mediana = valores.length ? valores[Math.floor(valores.length / 2)] : null;
  const { tope, marcas } = escala(Math.max(...valores, 0));
  const px = (t: number) => izq + ((t - desde) / Math.max(1, hasta - desde)) * (ANCHO - izq - 10);
  const py = (v: number) => arriba + (alto - arriba - abajo) * (1 - v / tope);
  const semanas: number[] = [];
  for (let t = desde; t <= hasta; t += 7 * 86400_000) semanas.push(t);

  return (
    <div className="grafico" ref={ref} onMouseLeave={() => setTip(null)}>
      <svg viewBox={`0 0 ${ANCHO} ${alto}`} role="img" aria-label="Valor por post publicado">
        {marcas.map((m) => (
          <g key={m}>
            <line className={m === 0 ? "base" : "rejilla"} x1={izq} x2={ANCHO} y1={py(m)} y2={py(m)} />
            <text className="eje" x={izq - 8} y={py(m) + 4} textAnchor="end">{formatoY(m)}</text>
          </g>
        ))}
        {semanas.map((t) => <text key={t} className="eje" x={px(t)} y={alto - 5} textAnchor="middle">{etiquetaX(t)}</text>)}
        {mediana != null && (
          <g>
            <line x1={izq} x2={ANCHO} y1={py(mediana)} y2={py(mediana)} stroke="var(--tinta-2)" strokeDasharray="3 4" strokeWidth={1} />
            <text className="eje" x={izq + 6} y={py(mediana) - 5}>mediana {formatoY(mediana)}</text>
          </g>
        )}
        {validos.map((d, i) => {
          const cx = px(x(d)), cy = py(y(d)!);
          return (
            <g key={i} style={{ cursor: alPulsar ? "pointer" : undefined }} onClick={() => alPulsar?.(d)}
              onMouseEnter={() => setTip({ x: `${(cx / ANCHO) * 100}%`, y: `${(cy / alto) * 100}%`, contenido: etiqueta(d) })}>
              <circle cx={cx} cy={cy} r={12} fill="transparent" />
              <circle cx={cx} cy={cy} r={4.5} fill="var(--boligrafo)" stroke="var(--hoja)" strokeWidth={2} />
            </g>
          );
        })}
      </svg>
      {nodo}
    </div>
  );
}

/** Barras horizontales: destaca el mejor grupo y deja el resto en gris. Los grupos con pocos posts se atenúan. */
export function BarrasH({
  filas, formato, minimo = 3, destacar = true,
}: {
  filas: { grupo: string; valor: number | null; n: number }[];
  formato: (n: number) => string;
  minimo?: number;
  destacar?: boolean;
}) {
  const max = Math.max(...filas.map((f) => f.valor ?? 0), 0) || 1;
  const conDatos = filas.filter((f) => f.valor != null && f.n >= minimo);
  const mejor = destacar && conDatos.length > 1 ? conDatos.reduce((a, b) => ((b.valor ?? 0) > (a.valor ?? 0) ? b : a)) : null;
  return (
    <div className={`barras-h${destacar ? "" : " sin-destacar"}`}>
      {filas.map((f) => (
        <div key={f.grupo} className={`barra-h${f === mejor ? " destacada" : ""}${f.n < minimo ? " pocos" : ""}`}
          title={f.n < minimo ? `Solo ${f.n} post(s): todavía no alcanza para concluir` : undefined}>
          <span className="etiqueta">{f.grupo}{destacar && <small>{f.n}</small>}</span>
          <span className="pista"><i style={{ width: `${((f.valor ?? 0) / max) * 100}%` }} /></span>
          <span className="valor">{f.valor == null ? "–" : formato(f.valor)}</span>
        </div>
      ))}
    </div>
  );
}

/** Puntaje 1 a 5 como cinco casillas. */
export function Puntos5({ valor }: { valor: number }) {
  return (
    <span className="puntos5" aria-label={`${valor} de 5`}>
      {[1, 2, 3, 4, 5].map((i) => <i key={i} className={i <= Math.round(valor) ? "lleno" : ""} />)}
    </span>
  );
}

/** Línea simple (2px) con cruz y tooltip al pasar. El eje Y no arranca en cero: muestra la variación. */
export function Linea({
  datos, formatoY, etiquetaX, alto = 170,
}: {
  datos: { x: number; y: number }[];
  formatoY: (n: number) => string;
  etiquetaX: (t: number) => string;
  alto?: number;
}) {
  const { setTip, nodo } = useTip();
  const [ref, ANCHO] = useAncho();
  const [activo, setActivo] = useState<number | null>(null);
  const izq = 52, abajo = 22, arriba = 10;
  const ys = datos.map((d) => d.y);
  const min = Math.min(...ys), max = Math.max(...ys);
  const margen = Math.max(1, (max - min) * 0.15);
  const y0 = Math.floor(min - margen), y1 = Math.ceil(max + margen);
  const x0 = datos[0].x, x1 = datos[datos.length - 1].x;
  const px = (t: number) => izq + ((t - x0) / Math.max(1, x1 - x0)) * (ANCHO - izq - 8);
  const py = (v: number) => arriba + (alto - arriba - abajo) * (1 - (v - y0) / Math.max(1, y1 - y0));
  const marcas = [y0, (y0 + y1) / 2, y1];
  const ruta = datos.map((d, i) => `${i ? "L" : "M"}${px(d.x)},${py(d.y)}`).join(" ");
  const cada = Math.ceil(datos.length / Math.max(2, Math.floor((ANCHO - izq) / 80)));

  return (
    <div className="grafico" ref={ref} onMouseLeave={() => { setTip(null); setActivo(null); }}
      onMouseMove={(e) => {
        const caja = e.currentTarget.getBoundingClientRect();
        const t = x0 + ((e.clientX - caja.left - izq) / (ANCHO - izq - 8)) * (x1 - x0);
        const i = datos.reduce((m, d, k) => (Math.abs(d.x - t) < Math.abs(datos[m].x - t) ? k : m), 0);
        setActivo(i);
        setTip({ x: `${px(datos[i].x)}px`, y: `${py(datos[i].y)}px`, contenido: <><b>{etiquetaX(datos[i].x)}</b><div>{formatoY(datos[i].y)}</div></> });
      }}>
      <svg viewBox={`0 0 ${ANCHO} ${alto}`} role="img" aria-label="Evolución en el tiempo">
        {marcas.map((m) => (
          <g key={m}>
            <line className="rejilla" x1={izq} x2={ANCHO} y1={py(m)} y2={py(m)} />
            <text className="eje" x={izq - 8} y={py(m) + 4} textAnchor="end">{formatoY(m)}</text>
          </g>
        ))}
        {datos.map((d, i) => i % cada === 0 && <text key={d.x} className="eje" x={px(d.x)} y={alto - 5} textAnchor="middle">{etiquetaX(d.x)}</text>)}
        <path d={ruta} fill="none" stroke="var(--boligrafo)" strokeWidth={2} strokeLinejoin="round" />
        {activo != null && (
          <g>
            <line x1={px(datos[activo].x)} x2={px(datos[activo].x)} y1={arriba} y2={alto - abajo} stroke="var(--tinta-3)" strokeWidth={1} />
            <circle cx={px(datos[activo].x)} cy={py(datos[activo].y)} r={4.5} fill="var(--boligrafo)" stroke="var(--hoja)" strokeWidth={2} />
          </g>
        )}
      </svg>
      {nodo}
    </div>
  );
}
