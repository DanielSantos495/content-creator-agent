import { useState } from "react";
import { api } from "../api";
import { BarrasDiarias, BarrasH, Puntos5 } from "../componentes/Graficos";
import { compacto, diaMes, num, pct, useDatos } from "../util";

const NOMBRES: Record<string, string> = { investigador: "Investigador", estratega: "Estratega", creador: "Creador", revisor: "Revisor", analista: "Analista" };

export function Agente() {
  const [dias, setDias] = useState(30);
  const { datos: a, error } = useDatos(() => api.aporte(dias), [dias]);
  if (error) return <div className="aviso mal">{error}</div>;

  return (
    <>
      <div className="cabecera">
        <div>
          <h1>Lo que hace el agente</h1>
          <p className="bajada">Cuánto produce, qué tan bien lo hace sin ayuda y cuánto cuesta en tokens.</p>
        </div>
        <div className="segmentos" role="group" aria-label="Periodo">
          {[7, 30, 90].map((d) => <button key={d} aria-pressed={dias === d} onClick={() => setDias(d)}>{d} días</button>)}
        </div>
      </div>
      {!a && <div className="cargando">Cargando…</div>}
      {a && (
        <>
          <div className="columnas">
            <section className="seccion">
              <div className="seccion-cabeza"><h2>De la idea a la publicación</h2></div>
              <BarrasH formato={(v) => num(v)} minimo={0} destacar={false} filas={[
                { grupo: "Ideas del Estratega", valor: a.embudo.ideas, n: a.embudo.ideas },
                { grupo: "Pasaron el Revisor", valor: a.embudo.pasaron_revisor, n: a.embudo.pasaron_revisor },
                { grupo: "Aprobadas por ti", valor: a.embudo.aprobados_por_ti, n: a.embudo.aprobados_por_ti },
                { grupo: "Publicadas", valor: a.embudo.publicados, n: a.embudo.publicados },
              ]} />
              <p className="meta" style={{ marginTop: 10 }}>
                El Revisor descartó {a.rechazos_revisor} y tú {a.rechazos_tuyos.length}.
              </p>
            </section>

            <section className="seccion">
              <div className="seccion-cabeza"><h2>Publicado sin editar</h2></div>
              <p style={{ fontSize: 30, fontWeight: 650, fontStretch: "85%", margin: "0 0 2px", lineHeight: 1.1 }}>{pct(a.tasa_sin_editar, 0)}</p>
              <div className="medidor" aria-hidden>
                <i style={{ width: `${(a.tasa_sin_editar ?? 0) * 100}%` }} />
                <b style={{ left: `${a.meta_sin_editar * 100}%` }} />
              </div>
              <p className="meta">
                {a.publicados_sin_editar} de {a.embudo.publicados} publicados salieron tal como los dejó el agente. La meta de la Fase 3 es
                más de {pct(a.meta_sin_editar, 0)} (la marca negra) durante dos semanas.
              </p>
            </section>
          </div>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Calidad según el Revisor</h2><span className="meta">Promedio de 1 a 5 en los posts que revisó</span></div>
            <div className="columnas">
              <div className="criterios" style={{ gridTemplateColumns: "120px 104px 50px" }}>
                {Object.entries(a.criterios).map(([nombre, v]) => (
                  <div key={nombre} style={{ display: "contents" }}>
                    <span style={{ textTransform: "capitalize" }}>{nombre}</span>
                    <Puntos5 valor={v} />
                    <b>{v.toLocaleString("es-CO", { maximumFractionDigits: 1 })}</b>
                  </div>
                ))}
              </div>
              <div>
                <h3>Datos que verificó en la web</h3>
                <p className="meta" style={{ marginTop: 0 }}>
                  {num(a.datos_verificados.confirmado ?? 0)} confirmados, {num(a.datos_verificados.dudoso ?? 0)} dudosos y{" "}
                  {num(a.datos_verificados.falso ?? 0)} falsos. Un post con un dato dudoso o falso no llega a la cola.
                </p>
              </div>
            </div>
          </section>

          <section className="seccion">
            <div className="seccion-cabeza">
              <h2>Costo en tokens</h2>
              <span className="meta">{compacto(a.tokens_total)} en {dias} días{a.tokens_por_post_listo ? `, ${compacto(a.tokens_por_post_listo)} por post que llegó a la cola` : ""}</span>
            </div>
            <div className="columnas">
              <BarrasDiarias datos={a.uso_diario} series={[{ clave: "tokens", nombre: "Tokens", color: "var(--boligrafo)" }]} formato={compacto}
                etiquetaDia={(d) => diaMes(d)} alto={180} />
              <table className="tabla">
                <thead><tr><th>Agente</th><th className="n">Tokens</th><th className="n">Llamadas</th><th className="n">Búsquedas</th></tr></thead>
                <tbody>
                  {a.uso.map((u) => (
                    <tr key={u.agente}>
                      <td>{NOMBRES[u.agente] ?? u.agente}</td>
                      <td className="n">{compacto(u.entrada + u.salida)}</td>
                      <td className="n">{num(u.llamadas)}</td>
                      <td className="n">{num(u.busquedas)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <div className="columnas-iguales">
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Tus rechazos</h2><span className="meta">El Estratega los lee antes de elegir</span></div>
              {a.rechazos_tuyos.length === 0 && <p className="meta">No has rechazado posts en este periodo.</p>}
              <ul className="lista-datos">
                {a.rechazos_tuyos.map((r) => (
                  <li key={r.id} style={{ gridTemplateColumns: "1fr" }}>
                    <span>“{r.motivo}”<span className="ayuda"><a href={`#/post/${r.id}`}>{r.tema}</a></span></span>
                  </li>
                ))}
              </ul>
            </section>

            <section className="seccion">
              <div className="seccion-cabeza"><h2>Señales encontradas</h2></div>
              <table className="tabla">
                <thead><tr><th>Fuente</th><th className="n">Señales</th><th className="n">Usadas</th></tr></thead>
                <tbody>
                  {a.senales.map((s) => <tr key={s.fuente}><td style={{ textTransform: "capitalize" }}>{s.fuente}</td><td className="n">{s.n}</td><td className="n">{s.usadas}</td></tr>)}
                </tbody>
              </table>
            </section>
          </div>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Lo que está aprendiendo</h2><span className="meta">Hipótesis y aprendizajes del Analista</span></div>
            {a.hipotesis.length === 0 && a.aprendizajes.length === 0 && (
              <p className="meta">El Analista todavía no ha registrado hipótesis. Aparecen aquí cuando empiece a medir.</p>
            )}
            <ul className="lista-datos">
              {a.aprendizajes.map((l, i) => (
                <li key={`a${i}`}><span className="estado bien">Aprendido</span><span>{l.texto}</span></li>
              ))}
              {a.hipotesis.map((h, i) => (
                <li key={`h${i}`}>
                  <span className={`estado ${h.estado === "confirmada" ? "bien" : h.estado === "descartada" ? "mal" : "neutro"}`}>{h.estado}</span>
                  <span>{h.enunciado}{h.evidencia && <span className="ayuda">{h.evidencia}</span>}</span>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </>
  );
}
