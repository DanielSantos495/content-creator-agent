import { useMemo, useState } from "react";
import { api, urlSlide, type Corte, type FilaResultado, type Resultados as TResultados } from "../api";
import { BarrasDiarias, BarrasH, Linea, PuntosTiempo } from "../componentes/Graficos";
import { IconoBajar, IconoSubir } from "../componentes/Iconos";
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
    <div className="decision seccion">
      <h3>{titulo}<span className="meta">tasa por grupo</span></h3>
      <BarrasH filas={cortes.map((c) => ({ grupo: etiqueta(c.grupo), valor: c.tasa, n: c.posts }))} formato={(v) => pct(v)} minimo={MINIMO} />
      <p className="nota-mano">{lectura(cortes, etiqueta)}</p>
    </div>
  );
}

function Cifra({ nombre, valor, antes, formato, dias, comparable }: { nombre: string; valor?: number | null; antes?: number | null; formato: (n: number) => string; dias: number; comparable: boolean }) {
  // Solo se compara si el periodo anterior tuvo suficientes posts medidos; si no, el porcentaje engaña.
  const cambio = comparable && valor != null && antes ? (valor - antes) / antes : null;
  const clase = cambio == null ? "" : Math.abs(cambio) < 0.01 ? "igual" : cambio > 0 ? "sube" : "baja";
  return (
    <div className="cifra">
      <dt>{nombre}</dt>
      <dd>
        {valor == null ? "–" : formato(valor)}
        {cambio != null && (
          <span className={`variacion ${clase}`} aria-label={`${cambio > 0 ? "sube" : "baja"} ${pct(Math.abs(cambio), 0)}`}>
            {clase === "sube" ? <IconoSubir /> : clase === "baja" ? <IconoBajar /> : null}{pct(Math.abs(cambio), 0)}
          </span>
        )}
      </dd>
      <span className="comparado">{cambio != null ? `vs ${formato(antes!)} los ${dias} días anteriores` : "Sin datos suficientes del periodo anterior"}</span>
    </div>
  );
}

type Bajo = Exclude<TResultados["bajo_rendimiento"], []>["posts"][number];

/** Posts por debajo del 75 % de la mediana del periodo, con el motivo y su contexto para buscar el patrón. */
function BajoRendimiento({ datos, medidos }: { datos: TResultados["bajo_rendimiento"]; medidos: number }) {
  if (Array.isArray(datos)) {
    return (
      <section className="seccion">
        <div className="seccion-cabeza"><h2>Bajo rendimiento</h2></div>
        <p className="meta" style={{ margin: 0 }}>
          {medidos < 5 ? "Hacen falta al menos 5 posts medidos en el periodo para comparar contra la mediana." : "Ningún post quedó por debajo del 75 % de la mediana en este periodo."}
        </p>
      </section>
    );
  }
  const conteo = (clave: (f: Bajo) => string) => {
    const m = new Map<string, number>();
    datos.posts.forEach((f) => m.set(clave(f), (m.get(clave(f)) ?? 0) + 1));
    return [...m.entries()].sort((a, b) => b[1] - a[1])[0];
  };
  const pilar = conteo((f) => f.pilar ?? "sin pilar");
  const formato = conteo((f) => nombreFormato(f.formato));
  return (
    <section className="seccion" id="bajo-rendimiento">
      <div className="seccion-cabeza">
        <h2>Bajo rendimiento <span className="estado mal" style={{ marginLeft: 6 }}>{datos.posts.length}</span></h2>
        <span className="meta">Tasa o alcance por debajo del 75 % de la mediana del periodo ({pct(datos.mediana_tasa)} de tasa, {compacto(datos.mediana_alcance)} de alcance)</span>
      </div>
      <p className="nota-mano" style={{ margin: "0 0 12px" }}>
        {pilar[1] > 1 ? `${pilar[1]} de ${datos.posts.length} son de «${pilar[0]}». ` : ""}
        {formato[1] > 1 ? `${formato[1]} son ${formato[0].toLowerCase()}.` : ""}
        {pilar[1] <= 1 && formato[1] <= 1 ? "No se repite un pilar ni un formato: por ahora no hay un patrón claro." : ""}
      </p>
      <div className="bajos">
        {datos.posts.map((f) => (
          <a key={f.id} href={`#/post/${f.id}`} className="bajo">
            <img src={urlSlide(f.id, 1, f.actualizado)} alt="" loading="lazy" />
            <span className="bajo-cuerpo">
              <b>{f.tema}</b>
              <span className="bajo-motivos">
                {f.motivos.includes("tasa") && f.vs_tasa != null && <span className="estado mal">Tasa {pct(Math.abs(f.vs_tasa), 0)} bajo la mediana</span>}
                {f.motivos.includes("alcance") && f.vs_alcance != null && <span className="estado alerta">Alcance {pct(Math.abs(f.vs_alcance), 0)} bajo la mediana</span>}
              </span>
              <span className="meta">
                {fechaCorta(f.publicado!)}, {String(f.hora).padStart(2, "0")}:00 · {nombreFormato(f.formato)}{f.voz === "peludo" ? " · narra el peludo" : ""} · {f.pilar}
              </span>
              <span className="meta">Tasa {pct(f.tasa)} · alcance {num(f.metricas?.alcance)} · {num(f.metricas?.guardados)} guardados</span>
            </span>
          </a>
        ))}
      </div>
    </section>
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
  const comparable = !!r && r.anterior.medidos >= Math.max(3, r.medidos / 2);
  const etiquetaDia = (d: string) => diaMes(d);

  return (
    <>
      <div className="cabecera">
        <div>
          <h1>Resultados</h1>
          <p className="bajada">
            La métrica principal es <strong>guardados + compartidos sobre alcance</strong>: dice si el contenido le sirve a la gente, no solo si lo vio.
          </p>
        </div>
        <div className="grupo-botones">
          {r && <span className="meta">{r.publicados} publicados, {r.medidos} con métricas</span>}
          <div className="segmentos" role="group" aria-label="Periodo">
            {[7, 30, 90].map((d) => <button key={d} aria-pressed={dias === d} onClick={() => setDias(d)}>{d} días</button>)}
          </div>
        </div>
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
            <Cifra nombre="Alcance" valor={r.totales.alcance} antes={r.anterior.totales.alcance} formato={compacto} dias={dias} comparable={comparable} />
            <Cifra nombre="Guardados" valor={r.totales.guardados} antes={r.anterior.totales.guardados} formato={num} dias={dias} comparable={comparable} />
            <Cifra nombre="Compartidos" valor={r.totales.compartidos} antes={r.anterior.totales.compartidos} formato={num} dias={dias} comparable={comparable} />
            <Cifra nombre="Tasa media" valor={r.tasa_media} antes={r.anterior.tasa_media} formato={(v) => pct(v)} dias={dias} comparable={comparable} />
            <Cifra nombre="Seguidores ganados" valor={r.totales.seguidores} antes={r.anterior.totales.seguidores} formato={num} dias={dias} comparable={comparable} />
          </dl>

          <div className="columnas-iguales">
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Alcance por día de publicación</h2></div>
              <BarrasDiarias datos={r.serie} series={[{ clave: "alcance", nombre: "Alcance", color: "var(--boligrafo)" }]}
                formato={compacto} etiquetaDia={etiquetaDia} />
            </section>
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Guardados y compartidos</h2></div>
              <BarrasDiarias datos={r.serie} formato={num} etiquetaDia={etiquetaDia} series={[
                { clave: "guardados", nombre: "Guardados", color: "var(--boligrafo)" },
                { clave: "compartidos", nombre: "Compartidos", color: "var(--naranja)" },
              ]} />
            </section>
          </div>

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

          <div className="seccion-cabeza" style={{ marginTop: 28, marginBottom: 0 }}>
            <h2 style={{ fontSize: 18 }}>Para decidir</h2>
            <span className="meta">Rayados: grupos con menos de {MINIMO} posts, todavía no alcanzan para concluir</span>
          </div>
          <div className="decisiones" style={{ marginTop: 12 }}>
              <Decision titulo="Pilar" cortes={r.cortes.pilar} clave="pilar" />
              <Decision titulo="Formato" cortes={r.cortes.formato} clave="formato" />
              <Decision titulo="Voz" cortes={r.cortes.voz} clave="voz" />
              <Decision titulo="Hora de publicación" cortes={r.cortes.hora} clave="hora" />
              <Decision titulo="Paleta" cortes={r.cortes.paleta} clave="paleta" />
              {r.cortes.gancho.length > 0 && <Decision titulo="Tipo de gancho" cortes={r.cortes.gancho} clave="gancho" />}
          </div>

          <BajoRendimiento datos={r.bajo_rendimiento} medidos={r.medidos} />

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Todos los posts del periodo</h2></div>
            <TablaPosts filas={r.posts} />
          </section>
        </>
      )}
    </>
  );
}
