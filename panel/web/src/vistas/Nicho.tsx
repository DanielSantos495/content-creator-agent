import { useEffect, useMemo, useState, type ReactNode } from "react";
import { api, type Nicho as TNicho, type Paleta } from "../api";
import { useDatos } from "../util";

const PAPELES = ["liso", "rayado", "cuadriculado"];
const COMPOSICIONES = ["clasica", "invertida", "centro", "nota"];
const EDITABLES = ["audiencia", "promesa", "objetivo_futuro", "frecuencia", "pilares", "prohibido", "fuentes", "tono", "cta", "estilo_visual"] as const;

function Lista({ valores, alCambiar, placeholder }: { valores: string[]; alCambiar: (v: string[]) => void; placeholder: string }) {
  return (
    <div className="editor-lista">
      {valores.map((v, i) => (
        <div className="item" key={i}>
          <input type="text" value={v} onChange={(e) => alCambiar(valores.map((x, k) => (k === i ? e.target.value : x)))} />
          <button type="button" onClick={() => alCambiar(valores.filter((_, k) => k !== i))} aria-label={`Quitar ${v}`}>×</button>
        </div>
      ))}
      <div><button type="button" className="boton texto" onClick={() => alCambiar([...valores, ""])}>Agregar {placeholder}</button></div>
    </div>
  );
}

function Campo({ titulo, ayuda, children }: { titulo: string; ayuda?: string; children: ReactNode }) {
  return <label className="campo"><span>{titulo}</span>{children}{ayuda && <small>{ayuda}</small>}</label>;
}

function Texto({ valor, alCambiar, filas = 2 }: { valor: string; alCambiar: (v: string) => void; filas?: number }) {
  return <textarea rows={filas} value={valor} onChange={(e) => alCambiar(e.target.value)} />;
}

function EditorPaleta({ nombre, p, tinta, alCambiar, alQuitar }: { nombre: string; p: Paleta; tinta: string; alCambiar: (p: Paleta) => void; alQuitar?: () => void }) {
  return (
    <div className="paleta">
      <div className="muestra" style={{ background: p.papel, color: tinta, ["--m" as string]: p.marcador }}>
        <u>Tu peludo</u> también
        <em style={{ background: p.acento }} />
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 6 }}>
        <b style={{ fontSize: 14 }}>{nombre}</b>
        {alQuitar && <button type="button" className="boton texto peligro" onClick={alQuitar}>Quitar</button>}
      </div>
      <div className="colores">
        {(["papel", "acento", "marcador"] as const).map((k) => (
          <label key={k}>{k}<input type="color" value={p[k]} onChange={(e) => alCambiar({ ...p, [k]: e.target.value.toUpperCase() })} /></label>
        ))}
      </div>
    </div>
  );
}

function Prompts({ version }: { version: number }) {
  const { datos } = useDatos(api.prompts, [version]);
  const [activo, setActivo] = useState("creador");
  const actual = datos?.find((p) => p.agente === activo);
  const partes = useMemo(() => {
    if (!actual) return null;
    const m = actual.prompt.match(/<nicho>[\s\S]*?<\/nicho>/);
    if (!m || m.index == null) return [actual.prompt];
    return [actual.prompt.slice(0, m.index), m[0], actual.prompt.slice(m.index + m[0].length)];
  }, [actual]);
  return (
    <section className="seccion" style={{ position: "sticky", top: 16 }}>
      <div className="seccion-cabeza"><h2>Así le llega a cada agente</h2></div>
      <p className="meta" style={{ marginTop: -6 }}>Prompt de sistema real, armado con el nicho guardado. En azul, la parte que sale de este formulario.</p>
      <div className="prompt-pestanas" role="tablist">
        {datos?.map((p) => (
          <button key={p.agente} role="tab" aria-selected={p.agente === activo} onClick={() => setActivo(p.agente)}>{p.nombre}</button>
        ))}
      </div>
      {actual && partes && (
        <pre className="prompt" role="tabpanel" aria-label={`Prompt del ${actual.nombre}`}>
          {partes.length === 3 ? <>{partes[0]}<mark>{partes[1]}</mark>{partes[2]}</> : partes[0]}
        </pre>
      )}
      {actual && <p className="meta">{actual.hace} Las reglas fijas de cada agente se cambian en su código.</p>}
    </section>
  );
}

export function Nicho() {
  const { datos, error, recargar } = useDatos(api.nicho);
  const [n, setN] = useState<TNicho | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [mensaje, setMensaje] = useState<{ tipo: "bien" | "mal"; texto: string } | null>(null);
  const [version, setVersion] = useState(0);
  const [nuevaPaleta, setNuevaPaleta] = useState("");

  useEffect(() => { if (datos) setN(structuredClone(datos.nicho)); }, [datos]);
  if (error) return <div className="aviso mal">{error}</div>;
  if (!n || !datos) return <div className="cargando">Cargando…</div>;

  const original = datos.nicho;
  const cambiados = EDITABLES.filter((k) => JSON.stringify(n[k]) !== JSON.stringify(original[k]));
  const poner = <K extends keyof TNicho>(k: K, v: TNicho[K]) => setN({ ...n, [k]: v });
  const estilo = n.estilo_visual;
  const ponerEstilo = (cambio: Partial<TNicho["estilo_visual"]>) => poner("estilo_visual", { ...estilo, ...cambio });

  const guardar = async () => {
    setGuardando(true);
    setMensaje(null);
    try {
      const cambios = Object.fromEntries(cambiados.map((k) => [k, n[k]]));
      await api.guardarNicho(cambios as Partial<TNicho>);
      await recargar();
      setVersion((v) => v + 1);
      setMensaje({ tipo: "bien", texto: `Guardado en ${datos.archivo}. El próximo «agente diario» ya usa estos cambios.` });
    } catch (e) {
      setMensaje({ tipo: "mal", texto: (e as Error).message });
    } finally {
      setGuardando(false);
    }
  };

  return (
    <>
      <h1>Nicho y prompts</h1>
      <p className="bajada">
        Todo lo que los agentes saben de la cuenta sale de <code>{datos.archivo}</code>. Lo que cambies aquí entra en el prompt de
        cada agente desde la próxima corrida. Los comentarios del archivo se conservan.
      </p>
      {mensaje && <div className={`aviso ${mensaje.tipo}`}>{mensaje.texto}</div>}

      <div className="columnas">
        <div>
          <section className="seccion">
            <div className="seccion-cabeza"><h2>Para quién y para qué</h2></div>
            <Campo titulo="Audiencia"><Texto valor={n.audiencia} alCambiar={(v) => poner("audiencia", v)} /></Campo>
            <Campo titulo="Promesa de la cuenta"><input type="text" value={n.promesa} onChange={(e) => poner("promesa", e.target.value)} /></Campo>
            <Campo titulo="Objetivo a futuro" ayuda="Contexto interno: los agentes no lo mencionan en el contenido.">
              <input type="text" value={n.objetivo_futuro ?? ""} onChange={(e) => poner("objetivo_futuro", e.target.value)} />
            </Campo>
            <Campo titulo="Frecuencia" ayuda="El pipeline lee el número: «2 posts al día» prepara dos (máximo 5).">
              <input type="text" value={n.frecuencia} onChange={(e) => poner("frecuencia", e.target.value)} />
            </Campo>
          </section>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Pilares</h2><span className="meta">El Estratega solo elige temas de estos pilares</span></div>
            <Lista valores={n.pilares} alCambiar={(v) => poner("pilares", v)} placeholder="pilar" />
          </section>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Prohibido</h2><span className="meta">El Revisor descarta todo lo que choque con esta lista</span></div>
            <Lista valores={n.prohibido} alCambiar={(v) => poner("prohibido", v)} placeholder="regla" />
          </section>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Tono y llamado a la acción</h2></div>
            <Campo titulo="Tono base"><Texto filas={3} valor={n.tono.base} alCambiar={(v) => poner("tono", { ...n.tono, base: v })} /></Campo>
            <Campo titulo="Cuando narra el peludo"><Texto filas={3} valor={n.tono.peludo_habla} alCambiar={(v) => poner("tono", { ...n.tono, peludo_habla: v })} /></Campo>
            <Campo titulo="CTA principal"><input type="text" value={n.cta.principal} onChange={(e) => poner("cta", { ...n.cta, principal: e.target.value })} /></Campo>
            <Campo titulo="CTA secundario"><input type="text" value={n.cta.secundario} onChange={(e) => poner("cta", { ...n.cta, secundario: e.target.value })} /></Campo>
          </section>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Dónde investiga</h2></div>
            <div className="columnas-iguales" style={{ gap: "0 24px" }}>
              <div><h3>Subreddits</h3><Lista valores={n.fuentes.subreddits ?? []} alCambiar={(v) => poner("fuentes", { ...n.fuentes, subreddits: v })} placeholder="subreddit" /></div>
              <div><h3>Palabras clave</h3><Lista valores={n.fuentes.palabras_clave ?? []} alCambiar={(v) => poner("fuentes", { ...n.fuentes, palabras_clave: v })} placeholder="palabra" /></div>
              <div><h3>Feeds RSS</h3><Lista valores={n.fuentes.rss ?? []} alCambiar={(v) => poner("fuentes", { ...n.fuentes, rss: v })} placeholder="feed" /></div>
              <div><h3>Cuentas de referencia</h3><Lista valores={n.fuentes.cuentas_referencia ?? []} alCambiar={(v) => poner("fuentes", { ...n.fuentes, cuentas_referencia: v })} placeholder="cuenta" /></div>
            </div>
          </section>

          <section className="seccion">
            <div className="seccion-cabeza"><h2>Línea gráfica</h2><span className="meta">Cada post toma una paleta, un papel y una composición distintos al anterior</span></div>
            <div className="paletas">
              {Object.entries(estilo.paletas).map(([nombre, p]) => (
                <EditorPaleta key={nombre} nombre={nombre} p={p} tinta={estilo.tinta}
                  alCambiar={(nueva) => ponerEstilo({ paletas: { ...estilo.paletas, [nombre]: nueva } })}
                  alQuitar={Object.keys(estilo.paletas).length > 1 ? () => {
                    const { [nombre]: _, ...resto } = estilo.paletas;
                    ponerEstilo({ paletas: resto });
                  } : undefined} />
              ))}
            </div>
            <form className="programar-en-linea" onSubmit={(e) => {
              e.preventDefault();
              const clave = nuevaPaleta.trim().toLowerCase().replace(/\s+/g, "-");
              if (!clave || estilo.paletas[clave]) return;
              ponerEstilo({ paletas: { ...estilo.paletas, [clave]: { papel: "#F7F3EA", acento: "#7A5C3E", marcador: "#F2C14E" } } });
              setNuevaPaleta("");
            }}>
              <input type="text" value={nuevaPaleta} onChange={(e) => setNuevaPaleta(e.target.value)} placeholder="Nombre de la paleta nueva" style={{ maxWidth: 260 }} />
              <button className="boton">Agregar paleta</button>
            </form>
            <div className="sub">
              <h3>Papeles</h3>
              <div className="opciones">
                {PAPELES.map((p) => (
                  <label key={p}><input type="checkbox" checked={estilo.papeles.includes(p)}
                    onChange={(e) => ponerEstilo({ papeles: e.target.checked ? [...estilo.papeles, p] : estilo.papeles.filter((x) => x !== p) })} />{p}</label>
                ))}
              </div>
              <h3 style={{ marginTop: 14 }}>Composiciones</h3>
              <div className="opciones">
                {COMPOSICIONES.map((c) => (
                  <label key={c}><input type="checkbox" checked={estilo.composiciones.includes(c)}
                    onChange={(e) => ponerEstilo({ composiciones: e.target.checked ? [...estilo.composiciones, c] : estilo.composiciones.filter((x) => x !== c) })} />{c}</label>
                ))}
              </div>
            </div>
          </section>

          {cambiados.length > 0 && (
            <div className="barra-guardar">
              <span>{cambiados.length === 1 ? "1 sección cambiada" : `${cambiados.length} secciones cambiadas`}</span>
              <div className="grupo-botones">
                <button className="boton" onClick={() => setN(structuredClone(original))}>Descartar</button>
                <button className="boton principal" disabled={guardando} onClick={guardar}>{guardando ? "Guardando…" : "Guardar en el nicho"}</button>
              </div>
            </div>
          )}
        </div>
        <Prompts version={version} />
      </div>
    </>
  );
}
