import { useMemo, useState } from "react";
import { api, type Corte, type FilaResultado } from "../api";
import { BarrasDiarias, BarrasH, Linea, PuntosTiempo } from "../componentes/Graficos";
import { compacto, diaMes, fechaCorta, nombreFormato, num, pct, useDatos } from "../util";

const MINIMO = 3; // posts por grupo antes de sacar conclusiones

const nombresGrupo: Record<string, (g: string) => string> = {
  formato: nombreFormato,
  voz: (g) => (g === "peludo" ? "Narra el peludo" : "Voz base"),
  pilar: (g) => g,
  paleta: (g) => g,
  hora: (g) => g,
  gancho: (g) => g,
};

/** Lectura honesta de un corte: compara el mejor grupo con el promedio del resto, solo si hay datos suficientes. */
function lectura(cortes: Corte[], etiqueta: (g: string) => string) {
  const validos = cortes.filter((c) => c.tasa != null && c.posts >= MINIMO);
  if (validos.length < 2) return `Faltan datos: hacen falta ${MINIMO} posts en al menos dos grupos.`;
  const [mejor, ...resto] = [...validos].sort((a, b) => b.tasa! - a.tasa!);
  const promedio = resto.reduce((s, c) => s + c.tasa!, 0) / resto.length;
  const veces = mejor.tasa! / promedio;
  if (veces < 1.1) return "Sin diferencia clara entre grupos por ahora.";
  return `${etiqueta(mejor.grupo)} rinde ${veces.toLocaleString("es-CO", { maximumFractionDigits: 1 })} veces más que el resto (${mejor.posts} posts).`;
}

function Decision({ titulo, cortes, clave }: { titulo: string; cortes: Corte[]; clave: keyof typeof nombresGrupo }) {
  const etiqueta = nombresGrupo[clave];
  return (
    <div className="decision">
      <h3>{titulo}<span className="meta">guardados + compartidos / alcance</span></h3>
      <BarrasH filas={cortes.map((c) => ({ grupo: etiqueta(c.grupo), valor: c.tasa, n: c.posts }))} formato={(v) => pct(v)} minimo={MINIMO} />
      <p className="nota-mano">{lectura(cortes, etiqueta)}</p>
    </div>
  );
}

type Orden = "dia" | "alcance" | "guardados" | "compartidos" | "tasa";

function TablaPosts({ filas }: { filas: FilaResultado[] }) {
  const [orden, setOrden] = useState<Orden>("dia");
  const valor = (f: FilaResultado, o: Orden) =>
    o === "dia" ? f.publicado ?? "" : o === "tasa" ? f.tasa ?? -1 : f.metricas?.[o] ?? -1;
  const ordenadas = [...filas].sort((a, b) => {
    const va = valor(a, orden), vb = valor(b, orden);
    return va < vb ? 1 : va > vb ? -1 : 0;
  });
  const Cab = ({ o, children, n }: { o: Orden; children: string; n?: boolean }) => (
    <th className={n ? "n" : ""}>
      <button onClick={() => setOrden(o)} aria-sort={orden === o ? "descending" : undefined}>{children}{orden === o ? " ↓" : ""}</button>
    </th>
  );
  return (
    <table className="tabla">
      <thead>
        <tr>
          <Cab o="dia">Fecha</Cab>
          <th>Post</th>
          <th>Pilar</th>
          <Cab o="alcance" n>Alcance</Cab>
          <Cab o="guardados" n>Guardados</Cab>
          <Cab o="compartidos" n>Compartidos</Cab>
          <Cab o="tasa" n>Tasa</Cab>
        </tr>
      </thead>
      <tbody>
        {ordenadas.map((f) => (
          <tr key={f.id}>
            <td>{fechaCorta(f.publicado!)}</td>
            <td><a href={`#/post/${f.id}`}>{f.tema}</a><div className="meta">{nombreFormato(f.formato)}{f.voz === "peludo" ? " · narra el peludo" : ""}</div></td>
            <td className="meta">{f.pilar}</td>
            <td className="n">{num(f.metricas?.alcance)}</td>
            <td className="n">{num(f.metricas?.guardados)}</td>
            <td className="n">{num(f.metricas?.compartidos)}</td>
            <td className="n"><b>{pct(f.tasa)}</b></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function Resultados() {
  const [dias, setDias] = useState(30);
  const { datos: r, error } = useDatos(() => api.resultados(dias), [dias]);
  const rango = useMemo(() => ({ desde: Date.now() - dias * 86400_000, hasta: Date.now() }), [dias, r]);
  const etiquetaDia = (d: string) => diaMes(d);

  return (
    <>
      <h1>Resultados</h1>
      <p className="bajada">
        Qué está funcionando en la cuenta. La métrica principal del nicho es <strong>guardados + compartidos sobre alcance</strong>:
        dice si el contenido le sirve a la gente, no solo si lo vio.
      </p>
      <div className="seccion-cabeza" style={{ marginBottom: 18 }}>
        <div className="segmentos" role="group" aria-label="Periodo">
          {[7, 30, 90].map((d) => <button key={d} aria-pressed={dias === d} onClick={() => setDias(d)}>{d} días</button>)}
        </div>
        {r && <span className="meta">{r.publicados} publicados, {r.medidos} con métricas</span>}
      </div>
      {error && <div className="aviso mal">{error}</div>}
      {!r && !error && <div className="cargando">Cargando…</div>}
      {r && r.medidos === 0 && (
        <p className="vacio-grande">
          Todavía no hay métricas en este periodo. Aparecen cuando el Analista mide los posts publicados (a las 24, 72 y 168 horas).
        </p>
      )}
      {r && r.medidos > 0 && (
        <>
          <dl className="cifras">
            <div className="cifra"><dt>Alcance</dt><dd>{compacto(r.totales.alcance)}</dd></div>
            <div className="cifra"><dt>Guardados</dt><dd>{num(r.totales.guardados)}</dd></div>
            <div className="cifra"><dt>Compartidos</dt><dd>{num(r.totales.compartidos)}</dd></div>
            <div className="cifra"><dt>Tasa media</dt><dd>{pct(r.tasa_media)}</dd></div>
            <div className="cifra"><dt>Seguidores ganados</dt><dd>{r.totales.seguidores != null ? num(r.totales.seguidores) : "–"}</dd></div>
            <div className="cifra"><dt>Me gusta</dt><dd>{compacto(r.totales.me_gusta)}</dd></div>
          </dl>

          <section className="seccion">
            <div className="columnas-iguales">
              <div>
                <h2 style={{ marginBottom: 10 }}>Alcance por día de publicación</h2>
                <BarrasDiarias datos={r.serie} series={[{ clave: "alcance", nombre: "Alcance", color: "var(--boligrafo)" }]}
                  formato={compacto} etiquetaDia={etiquetaDia} />
              </div>
              <div>
                <h2 style={{ marginBottom: 10 }}>Guardados y compartidos</h2>
                <BarrasDiarias datos={r.serie} formato={num} etiquetaDia={etiquetaDia} series={[
                  { clave: "guardados", nombre: "Guardados", color: "var(--boligrafo)" },
                  { clave: "compartidos", nombre: "Compartidos", color: "var(--naranja)" },
                ]} />
              </div>
            </div>
          </section>

          {r.seguidores.length > 1 && (
            <section className="seccion">
              <div className="seccion-cabeza">
                <h2>Seguidores</h2>
                <span className="meta">{num(r.seguidores[r.seguidores.length - 1].seguidores)} hoy, {r.seguidores[r.seguidores.length - 1].seguidores - r.seguidores[0].seguidores >= 0 ? "+" : ""}{num(r.seguidores[r.seguidores.length - 1].seguidores - r.seguidores[0].seguidores)} en el periodo</span>
              </div>
              <Linea datos={r.seguidores.map((s) => ({ x: new Date(`${s.dia}T12:00:00-05:00`).getTime(), y: s.seguidores }))}
                formatoY={num} etiquetaX={diaMes} />
            </section>
          )}

          <section className="seccion">
            <div className="seccion-cabeza">
              <h2>Tasa de cada post</h2>
              <span className="meta">Toca un punto para abrir el post</span>
            </div>
            <PuntosTiempo
              datos={r.posts}
              x={(f) => new Date(f.publicado!).getTime()}
              y={(f) => f.tasa}
              desde={rango.desde}
              hasta={rango.hasta}
              formatoY={(v) => pct(v, 0)}
              etiquetaX={(t) => diaMes(t)}
              etiqueta={(f) => <><b>{f.tema}</b><div>{pct(f.tasa)} · alcance {num(f.metricas?.alcance)}</div></>}
              alPulsar={(f) => (window.location.hash = `/post/${f.id}`)}
            />
          </section>

          <section className="seccion">
            <div className="seccion-cabeza">
              <h2>Para decidir</h2>
              <span className="meta">En gris claro, grupos con menos de {MINIMO} posts: todavía no alcanzan para concluir</span>
            </div>
            <div className="decisiones">
              <Decision titulo="Pilar" cortes={r.cortes.pilar} clave="pilar" />
              <Decision titulo="Formato" cortes={r.cortes.formato} clave="formato" />
              <Decision titulo="Voz" cortes={r.cortes.voz} clave="voz" />
              <Decision titulo="Hora de publicación" cortes={r.cortes.hora} clave="hora" />
              <Decision titulo="Paleta" cortes={r.cortes.paleta} clave="paleta" />
              {r.cortes.gancho.length > 0 && <Decision titulo="Tipo de gancho" cortes={r.cortes.gancho} clave="gancho" />}
            </div>
          </section>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Todos los posts del periodo</h2></div>
            <TablaPosts filas={r.posts} />
          </section>
        </>
      )}
    </>
  );
}
