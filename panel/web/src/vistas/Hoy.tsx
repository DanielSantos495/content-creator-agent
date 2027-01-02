import { api, urlSlide, type PostResumen, type Resumen } from "../api";
import { PostPorAprobar } from "../componentes/Posts";
import { claveDia, compacto, fecha, fechaCorta, hora, OFFSET, useDatos } from "../util";

function Frase({ r }: { r: Resumen }) {
  const partes: string[] = [];
  if (r.por_aprobar) partes.push(`${r.por_aprobar === 1 ? "Un post espera" : `${r.por_aprobar} posts esperan`} tu aprobación`);
  else partes.push("No hay nada esperando tu aprobación");
  const proximo = r.proximos.find((p) => p.programado_para);
  if (proximo) partes.push(`el próximo sale el ${fecha(proximo.programado_para!)} a las ${hora(proximo.programado_para!)}`);
  else if (!r.proximos.length) partes.push("y no hay publicaciones programadas");
  return <p className="bajada">{partes.join(", ")}.</p>;
}

function Semana({ programados }: { programados: PostResumen[] }) {
  const dias = Array.from({ length: 7 }, (_, i) => claveDia(new Date(Date.now() + i * 86400_000)));
  return (
    <ul className="agenda">
      {dias.map((d, i) => {
        const delDia = programados.filter((p) => p.programado_para && claveDia(p.programado_para) === d);
        const fechaDia = new Date(`${d}T12:00:00${OFFSET}`);
        return (
          <li key={d}>
            <span className="dia">{i === 0 ? "Hoy" : i === 1 ? "Mañana" : fechaCorta(fechaDia).split(", ")[0]}<small>{fechaCorta(fechaDia).split(", ").slice(1).join(" ")}</small></span>
            <div>
              {delDia.length === 0 && <span className="vacio">Sin publicación</span>}
              {delDia.map((p) => (
                <a key={p.id} href={`#/post/${p.id}`}>
                  <img src={urlSlide(p.id, 1, p.actualizado)} alt="" />
                  <span>{hora(p.programado_para!)} · {p.tema}</span>
                </a>
              ))}
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export function Hoy({ alCambiar }: { alCambiar: () => void }) {
  const resumen = useDatos(api.resumen);
  const cola = useDatos(() => api.posts(["revisado"]));
  const programados = useDatos(() => api.posts(["aprobado"]));
  const problemas = useDatos(() => api.posts(["revisar_manual", "error"]));

  const refrescar = () => {
    resumen.recargar();
    cola.recargar();
    programados.recargar();
    alCambiar();
  };
  const r = resumen.datos;
  if (resumen.error) return <div className="aviso mal">No se pudo leer la base del agente: {resumen.error}</div>;
  if (!r) return <div className="cargando">Cargando…</div>;
  const ocupados = (programados.datos || []).map((p) => p.programado_para);
  const usoTokens = r.tokens_hoy / r.presupuesto_tokens;

  return (
    <>
      <h1>{fecha(new Date()).replace(/^./, (c) => c.toUpperCase())}</h1>
      <Frase r={r} />

      <dl className="cifras">
        <div className="cifra"><dt>Por aprobar</dt><dd>{r.por_aprobar}</dd><span className="comparado">pasaron el Revisor</span></div>
        <div className="cifra"><dt>Programados</dt><dd>{r.estados.aprobado ?? 0}</dd><span className="comparado">aprobados, esperando su hora</span></div>
        <div className="cifra"><dt>Publicados hoy</dt><dd>{r.publicados_hoy}<small>de {r.max_posts_dia}</small></dd><span className="comparado">límite diario de seguridad</span></div>
        <div className="cifra">
          <dt>Tokens de Claude hoy</dt><dd>{compacto(r.tokens_hoy)}<small>de {compacto(r.presupuesto_tokens)}</small></dd>
          <div className="medidor" aria-hidden style={{ margin: "6px 0 0" }}><i style={{ width: `${Math.min(100, usoTokens * 100)}%`, background: usoTokens > .85 ? "var(--mal)" : undefined }} /></div>
        </div>
      </dl>

      {(r.alertas ?? []).filter((a) => !/^(manual|error)-|^pausa$/.test(a.clave)).map((a) => (
        <div key={a.clave} className={`aviso ${a.nivel === "urgente" ? "mal" : ""}`} style={a.nivel === "aviso" ? { borderColor: "#D9C08A", background: "#FBF4E4" } : undefined}>
          <b>{a.nivel === "urgente" ? "Urgente" : "Aviso"}:</b> {a.texto}
        </div>
      ))}

      {(problemas.datos?.length ?? 0) > 0 && (
        <section className="seccion">
          <div className="seccion-cabeza"><h2>Necesita que lo mires</h2></div>
          <ul className="lista-datos">
            {problemas.datos!.map((p) => (
              <li key={p.id}>
                <span className="estado mal">{p.estado === "revisar_manual" ? "Revisar a mano" : "Error"}</span>
                <span>
                  <a href={`#/post/${p.id}`}>{p.tema}</a>
                  <span className="ayuda">
                    {p.estado === "revisar_manual"
                      ? "La publicación se cortó y no se sabe si salió. Mira el perfil antes de volver a aprobarlo."
                      : p.error}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="columnas">
        <section className="seccion">
          <div className="seccion-cabeza">
            <h2>Por aprobar</h2>
            <span className="meta">Pasaron el Revisor. Nada se publica sin tu aprobación.</span>
          </div>
          {cola.datos && cola.datos.length === 0 && (
            <p className="vacio-grande">
              La cola está vacía. El agente prepara los posts del día a las 6:00 si la agenda automática está encendida
              (en <a href="#/conexiones">Conexiones</a>), o cuando corres <code>python -m agente diario</code>.
            </p>
          )}
          <div className="lista-posts">
            {cola.datos?.map((p) => <PostPorAprobar key={p.id} post={p} ocupados={ocupados} alCambiar={refrescar} />)}
          </div>
        </section>

        <div>
          <section className="seccion">
            <div className="seccion-cabeza">
              <h2>Próximos 7 días</h2>
              <a className="boton texto" href="#/calendario">Ver calendario</a>
            </div>
            <Semana programados={programados.datos || []} />
          </section>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Estado del agente</h2></div>
            <div className="ficha">
              <dl>
                <dt>Señales sin usar</dt><dd>{r.senales_sin_usar} de la última semana</dd>
                {r.ultimo_publicado && (
                  <>
                    <dt>Último publicado</dt>
                    <dd><a href={`#/post/${r.ultimo_publicado.id}`}>{r.ultimo_publicado.tema}</a></dd>
                  </>
                )}
              </dl>
            </div>
          </section>
        </div>
      </div>
    </>
  );
}
