import { useState } from "react";
import { api, urlSlide, type PostResumen } from "../api";
import { aInputLocal, desdeInputLocal, fecha, fechaCorta, hora, nombreFormato, siguiente18 } from "../util";

export function Tira({ post, max = 4 }: { post: PostResumen; max?: number }) {
  const n = Math.min(post.slides, max);
  return (
    <div className="tira" aria-hidden>
      {Array.from({ length: n }, (_, i) => (
        <img key={i} src={urlSlide(post.id, i + 1, post.actualizado)} alt="" loading="lazy" />
      ))}
      {post.slides > max && <span className="mas">+{post.slides - max}</span>}
    </div>
  );
}

export function claseEstado(estado: string) {
  if (estado === "publicado") return "info";
  if (estado === "aprobado") return "bien";
  if (estado === "revisado") return "alerta";
  if (estado === "error" || estado === "revisar_manual") return "mal";
  return "neutro";
}

export function DatosPost({ post }: { post: PostResumen }) {
  return (
    <div className="datos-post">
      <span>{post.pilar}</span>
      <span>{nombreFormato(post.formato)}{post.formato === "carrusel" ? ` de ${post.slides}` : ""}</span>
      {post.voz === "peludo" && <span>Narra el peludo</span>}
      {post.nota_revisor != null && <span>Revisor: mínimo {post.nota_revisor}/5</span>}
      {post.editado && <span>Editado a mano</span>}
    </div>
  );
}

/** Fila de un post en la cola, con aprobar, programar y rechazar en el mismo lugar. */
export function PostPorAprobar({ post, ocupados, alCambiar, solo = false }: { post: PostResumen; ocupados: (string | null)[]; alCambiar: () => void; solo?: boolean }) {
  const sugerida = siguiente18(ocupados);
  const [modo, setModo] = useState<"nada" | "programar" | "rechazar">("nada");
  const [cuando, setCuando] = useState(aInputLocal(sugerida));
  const [motivo, setMotivo] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const hacer = async (accion: () => Promise<unknown>) => {
    setOcupado(true);
    setError(null);
    try {
      await accion();
      alCambiar();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setOcupado(false);
    }
  };

  return (
    <article className="post-fila">
      <div>
        {solo ? <p className="meta" style={{ margin: 0 }}>Apruébalo para la próxima franja libre de las 18:00, elige otra hora o recházalo con un motivo.</p> : (
          <>
            <h3><a href={`#/post/${post.id}`}>{post.tema}</a></h3>
            <DatosPost post={post} />
            <a href={`#/post/${post.id}`} tabIndex={-1} className="tira-enlace"><Tira post={post} max={5} /></a>
          </>
        )}
        {modo === "programar" && (
          <form className="programar-en-linea" onSubmit={(e) => { e.preventDefault(); hacer(() => api.aprobar(post.id, desdeInputLocal(cuando))); }}>
            <input type="datetime-local" value={cuando} onChange={(e) => setCuando(e.target.value)} aria-label="Fecha y hora de publicación" required />
            <button className="boton" disabled={ocupado}>Aprobar para esa hora</button>
            <button type="button" className="boton texto" onClick={() => setModo("nada")}>Cancelar</button>
          </form>
        )}
        {modo === "rechazar" && (
          <form className="programar-en-linea" onSubmit={(e) => { e.preventDefault(); hacer(() => api.rechazar(post.id, motivo)); }}>
            <input type="text" value={motivo} onChange={(e) => setMotivo(e.target.value)} placeholder="Motivo: el Estratega lo tendrá en cuenta" style={{ flex: 1, minWidth: 220 }} required minLength={3} autoFocus />
            <button className="boton peligro" disabled={ocupado}>Descartar</button>
            <button type="button" className="boton texto" onClick={() => setModo("nada")}>Cancelar</button>
          </form>
        )}
        {error && <div className="aviso mal">{error}</div>}
      </div>
      <div className="acciones-fila">
        <button className="boton principal" disabled={ocupado} onClick={() => hacer(() => api.aprobar(post.id, sugerida.toISOString()))}>
          Aprobar para {fechaCorta(sugerida)}, {hora(sugerida)}
        </button>
        <div className="grupo-botones">
          <button className="boton texto" onClick={() => setModo("programar")}>Otra hora</button>
          <button className="boton texto peligro" onClick={() => setModo("rechazar")}>Rechazar</button>
        </div>
      </div>
    </article>
  );
}

export function cuandoSale(post: PostResumen) {
  if (post.estado === "publicado" && post.publicado) return `Publicado el ${fecha(post.publicado)} a las ${hora(post.publicado)}`;
  if (post.estado === "aprobado") {
    return post.programado_para
      ? `Sale el ${fecha(post.programado_para)} a las ${hora(post.programado_para)}`
      : "Sale en la próxima publicación";
  }
  return `Creado el ${fecha(post.creado)}`;
}
