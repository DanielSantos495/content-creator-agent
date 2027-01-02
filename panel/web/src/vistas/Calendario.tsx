import { useState } from "react";
import { api, urlSlide, type PostResumen } from "../api";
import { claveDia, fechaCorta, hora, OFFSET, useDatos } from "../util";

const DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"];
const MESES = new Intl.DateTimeFormat("es-CO", { month: "long", year: "numeric", timeZone: "America/Bogota" });

function Mes({ ancla, posts }: { ancla: Date; posts: PostResumen[] }) {
  const [anio, mes] = claveDia(ancla).split("-").map(Number);
  const primero = new Date(`${anio}-${String(mes).padStart(2, "0")}-01T12:00:00${OFFSET}`);
  const desfase = (primero.getUTCDay() + 6) % 7; // lunes primero
  const inicio = new Date(primero.getTime() - desfase * 86400_000);
  const hoy = claveDia(new Date());
  const porDia = new Map<string, PostResumen[]>();
  for (const p of posts) {
    const k = claveDia((p.publicado ?? p.programado_para)!);
    porDia.set(k, [...(porDia.get(k) || []), p]);
  }
  return (
    <div className="mes">
      {DIAS.map((d) => <div key={d} className="cab">{d}</div>)}
      {Array.from({ length: 42 }, (_, i) => {
        const dia = new Date(inicio.getTime() + i * 86400_000);
        const k = claveDia(dia);
        const fuera = Number(k.split("-")[1]) !== mes;
        return (
          <div key={k} className={`celda${fuera ? " fuera" : ""}${k === hoy ? " hoy" : ""}`}>
            <span className="numero">{Number(k.split("-")[2])}</span>
            {(porDia.get(k) || []).map((p) => (
              <a key={p.id} href={`#/post/${p.id}`} className={p.estado === "publicado" ? "publicado" : ""}
                title={`${p.estado === "publicado" ? "Publicado" : "Programado"} ${hora((p.publicado ?? p.programado_para)!)}`}>
                <img src={urlSlide(p.id, 1, p.actualizado)} alt="" loading="lazy" />
                <span>{hora((p.publicado ?? p.programado_para)!)} {p.tema}</span>
              </a>
            ))}
          </div>
        );
      })}
    </div>
  );
}

/** Así se verá el perfil: lo programado arriba (como quedará), luego lo ya publicado. */
function Tarjeta({ p }: { p: PostResumen }) {
  const programado = p.estado !== "publicado";
  const cuando = programado ? p.programado_para : p.publicado;
  return (
    <a href={`#/post/${p.id}`} className={`tarjeta-feed${programado ? " programada" : ""}`}>
      <span className="tarjeta-imagen">
        <img src={urlSlide(p.id, 1, p.actualizado)} alt="" loading="lazy" />
        {p.formato === "carrusel" && <span className="icono-carrusel" title={`Carrusel de ${p.slides}`} aria-hidden />}
      </span>
      <span className="tarjeta-pie">
        <span className="tarjeta-titulo">{p.tema}</span>
        <span className="tarjeta-meta">
          <span className={`estado ${programado ? "bien" : "info"}`}>{programado ? "Programado" : "Publicado"}</span>
          <span>{cuando ? `${fechaCorta(cuando)}, ${hora(cuando)}` : "Próxima publicación"}</span>
        </span>
      </span>
    </a>
  );
}

/** Así se verá el perfil: lo programado arriba (como quedará), luego lo ya publicado. */
function Feed({ programados, publicados }: { programados: PostResumen[]; publicados: PostResumen[] }) {
  const futuros = [...programados].sort((a, b) => (b.programado_para ?? "9").localeCompare(a.programado_para ?? "9"));
  return (
    <>
      {futuros.length > 0 && (
        <>
          <h3 className="titulo-feed">Programados <span className="meta">{futuros.length}, en el orden en que quedarán en el perfil</span></h3>
          <div className="feed">{futuros.map((p) => <Tarjeta key={p.id} p={p} />)}</div>
        </>
      )}
      <h3 className="titulo-feed">Publicados <span className="meta">{publicados.length}</span></h3>
      <div className="feed">{publicados.map((p) => <Tarjeta key={p.id} p={p} />)}</div>
      <p className="meta" style={{ marginTop: 12 }}>En la cuadrícula del perfil, Instagram recorta cada post al centro (3:4).</p>
    </>
  );
}

export function Calendario() {
  const [vista, setVista] = useState<"mes" | "feed">("mes");
  const [ancla, setAncla] = useState(new Date());
  const [anio, mes] = claveDia(ancla).split("-").map(Number);
  const desde = new Date(Date.UTC(anio, mes - 1, 1) - 8 * 86400_000);
  const hasta = new Date(Date.UTC(anio, mes, 1) + 15 * 86400_000);
  const delMes = useDatos(() => api.calendario(desde, hasta), [anio, mes]);
  const programados = useDatos(() => api.posts(["aprobado"]));
  const publicados = useDatos(() => api.posts(["publicado"]));
  const moverMes = (n: number) => setAncla(new Date(Date.UTC(anio, mes - 1 + n, 15)));

  return (
    <>
      <h1>Calendario</h1>
      <p className="bajada">Lo programado y lo publicado. Los programados salen en la publicación de las 18:00 (la agenda automática o <code>python -m agente publicar</code>) después de su hora.</p>
      <section className="seccion">
        <div className="seccion-cabeza">
          {vista === "mes" ? (
            <div className="grupo-botones">
              <button className="boton" onClick={() => moverMes(-1)} aria-label="Mes anterior">‹</button>
              <h2 style={{ minWidth: 190, textAlign: "center" }}>{MESES.format(new Date(Date.UTC(anio, mes - 1, 15))).replace(/^./, (c) => c.toUpperCase())}</h2>
              <button className="boton" onClick={() => moverMes(1)} aria-label="Mes siguiente">›</button>
              <button className="boton texto" onClick={() => setAncla(new Date())}>Hoy</button>
            </div>
          ) : <h2>Vista del perfil</h2>}
          {vista === "mes" && (
            <div className="leyenda" style={{ margin: "0 8px 0 auto" }}>
              <span><i style={{ background: "var(--info-suave)", outline: "1px solid #C9D8F2" }} />Programado</span>
              <span><i style={{ background: "var(--hundido)", outline: "1px solid var(--linea-fuerte)" }} />Publicado</span>
            </div>
          )}
          <div className="segmentos" role="group" aria-label="Vista">
            <button aria-pressed={vista === "mes"} onClick={() => setVista("mes")}>Mes</button>
            <button aria-pressed={vista === "feed"} onClick={() => setVista("feed")}>Perfil</button>
          </div>
        </div>
        {vista === "mes" && (delMes.datos ? <Mes ancla={ancla} posts={delMes.datos} /> : <div className="cargando">Cargando…</div>)}
        {vista === "feed" && programados.datos && publicados.datos && <Feed programados={programados.datos} publicados={publicados.datos} />}
      </section>
    </>
  );
}
