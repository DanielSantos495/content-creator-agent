import { useContext, useState } from "react";
import { api, urlSlide, type PostDetalle } from "../api";
import { Puntos5 } from "../componentes/Graficos";
import { claseEstado, cuandoSale, PostPorAprobar } from "../componentes/Posts";
import { EnLaNube, aInputLocal, desdeInputLocal, nombreFormato, nombresEstado, num, pct, siguiente18, useDatos } from "../util";

/** Cómo se verá en Instagram: carrusel deslizable y caption cortado en 125 caracteres como en la app. */
export function MaquetaIG({ post, cuenta }: { post: PostDetalle; cuenta: string }) {
  const [i, setI] = useState(0);
  const [abierto, setAbierto] = useState(false);
  const total = post.guion?.slides.length ?? post.slides;
  const caption = post.guion?.caption ?? "";
  const corte = 125;
  return (
    <div className="ig" aria-label="Vista previa en Instagram">
      <div className="ig-cabeza"><span className="avatar">{cuenta.slice(0, 1).toUpperCase()}</span><b>{cuenta}</b></div>
      <div className="ig-imagen">
        <img src={urlSlide(post.id, i + 1, post.actualizado)} alt={post.guion?.texto_alternativo ?? ""} />
        {total > 1 && <span className="ig-contador">{i + 1}/{total}</span>}
        {i > 0 && <button className="ig-flecha izq" onClick={() => setI(i - 1)} aria-label="Slide anterior">‹</button>}
        {i < total - 1 && <button className="ig-flecha der" onClick={() => setI(i + 1)} aria-label="Slide siguiente">›</button>}
      </div>
      {total > 1 && <div className="ig-puntos">{Array.from({ length: total }, (_, k) => <i key={k} className={k === i ? "activo" : ""} />)}</div>}
      <div className="ig-texto">
        <b>{cuenta}</b>{" "}
        {abierto || caption.length <= corte ? (
          <>
            <span className="corte-125">{caption.slice(0, corte)}</span>{caption.slice(corte)}
            {"\n\n"}<span className="hashtags">{post.guion?.hashtags.join(" ")}</span>
          </>
        ) : (
          <>{caption.slice(0, corte).trimEnd()}… <button onClick={() => setAbierto(true)}>más</button></>
        )}
      </div>
    </div>
  );
}

function Reprogramar({ post, alCambiar }: { post: PostDetalle; alCambiar: () => void }) {
  const [cuando, setCuando] = useState(aInputLocal(post.programado_para ?? siguiente18()));
  const [error, setError] = useState<string | null>(null);
  const guardar = async (para: string | null) => {
    try {
      await api.programar(post.id, para);
      alCambiar();
    } catch (e) {
      setError((e as Error).message);
    }
  };
  return (
    <>
      <form className="programar-en-linea" onSubmit={(e) => { e.preventDefault(); guardar(desdeInputLocal(cuando)); }}>
        <input type="datetime-local" value={cuando} onChange={(e) => setCuando(e.target.value)} aria-label="Nueva fecha" />
        <button className="boton">Cambiar hora</button>
        {post.programado_para && <button type="button" className="boton texto" onClick={() => guardar(null)}>Que salga en la próxima publicación</button>}
      </form>
      {error && <div className="aviso mal">{error}</div>}
    </>
  );
}

export function Post({ id, cuenta, alCambiar }: { id: number; cuenta: string; alCambiar: () => void }) {
  const { datos: p, error, recargar } = useDatos(() => api.post(id), [id]);
  const programados = useDatos(() => api.posts(["aprobado"]));
  const nube = useContext(EnLaNube);
  if (error) return <div className="aviso mal">{error}</div>;
  if (!p) return <div className="cargando">Cargando…</div>;
  const refrescar = () => { recargar(); programados.recargar(); alCambiar(); };
  const m = p.metricas;

  return (
    <>
      <p className="meta" style={{ margin: "0 0 10px" }}><button className="boton texto" onClick={() => history.back()}>← Volver</button></p>
      <h1>{p.tema}</h1>
      <p className="bajada"><span className={`estado ${claseEstado(p.estado)}`}>{nombresEstado[p.estado]}</span> · {cuandoSale(p)}</p>

      <div className="vista-post">
        <MaquetaIG post={p} cuenta={cuenta} />
        <div className="ficha">
          {p.estado === "revisado" && (
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Decisión</h2></div>
              <PostPorAprobar post={p} ocupados={(programados.datos || []).map((x) => x.programado_para)} alCambiar={refrescar} solo />
            </section>
          )}
          {p.estado === "aprobado" && (
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Programación</h2></div>
              <Reprogramar post={p} alCambiar={refrescar} />
            </section>
          )}

          {m && (
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Resultados</h2><span className="meta">a las {m.horas} h de publicado</span></div>
              <dl className="cifras">
                <div className="cifra"><dt>Alcance</dt><dd>{num(m.alcance)}</dd></div>
                <div className="cifra"><dt>Guardados</dt><dd>{num(m.guardados)}</dd></div>
                <div className="cifra"><dt>Compartidos</dt><dd>{num(m.compartidos)}</dd></div>
                <div className="cifra"><dt>Guardados + compartidos</dt><dd>{pct(m.alcance ? ((m.guardados ?? 0) + (m.compartidos ?? 0)) / m.alcance : null)}<small>del alcance</small></dd></div>
              </dl>
              {p.permalink && <a className="meta" href={p.permalink} target="_blank" rel="noreferrer">Ver en Instagram</a>}
            </section>
          )}

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Por qué este post</h2></div>
            <dl>
              <dt>Pilar</dt><dd>{p.pilar}</dd>
              <dt>Formato</dt><dd>{nombreFormato(p.formato)}{p.voz === "peludo" ? ", narra el peludo" : ""}</dd>
              {p.brief?.angulo && <><dt>Ángulo</dt><dd>{p.brief.angulo}</dd></>}
              {p.brief?.justificacion && <><dt>Estratega</dt><dd>{p.brief.justificacion}</dd></>}
              {p.senal && <><dt>Señal de origen</dt><dd><a href={p.senal.url} target="_blank" rel="noreferrer">{p.senal.tema}</a> <span className="meta">({p.senal.fuente}, {p.senal.evidencia})</span></dd></>}
              {p.diseno && <><dt>Diseño</dt><dd>Paleta {p.diseno.paleta}, papel {p.diseno.papel}, composición {p.diseno.composicion}</dd></>}
              {p.motivo_rechazo && <><dt>Motivo del descarte</dt><dd>{p.motivo_rechazo}</dd></>}
            </dl>
          </section>

          {p.revision && (
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Revisor</h2></div>
              <div className="criterios">
                {p.revision.criterios.map((c) => (
                  <div key={c.nombre} style={{ display: "contents" }}>
                    <span style={{ textTransform: "capitalize" }}>{c.nombre}</span>
                    <Puntos5 valor={c.puntaje} />
                    <span className="meta">{c.comentario}</span>
                  </div>
                ))}
              </div>
              {p.revision.datos.length > 0 && (
                <div className="sub">
                  <h3>Datos verificados</h3>
                  <ul className="lista-datos">
                    {p.revision.datos.map((d, k) => (
                      <li key={k}>
                        <span className={`estado ${d.veredicto === "confirmado" ? "bien" : d.veredicto === "dudoso" ? "alerta" : "mal"}`}>{d.veredicto}</span>
                        <span>{d.afirmacion}{d.fuente && <> · <a href={d.fuente} target="_blank" rel="noreferrer" className="meta">fuente</a></>}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>
          )}

          {p.guion && (
            <section className="seccion">
              <div className="seccion-cabeza"><h2>Texto de cada slide</h2>{!nube && <span className="meta">Para editar: {p.carpeta}/guion.json y luego «python -m agente rehacer {p.id}»</span>}</div>
              <ol style={{ paddingLeft: 20, margin: 0 }}>
                {p.guion.slides.map((s, k) => <li key={k} style={{ marginBottom: 8 }}><b>{s.titulo}</b><br /><span className="meta">{s.texto}</span></li>)}
              </ol>
            </section>
          )}
        </div>
      </div>
    </>
  );
}
