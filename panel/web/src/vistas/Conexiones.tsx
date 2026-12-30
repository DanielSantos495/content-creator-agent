import { useState, type ReactNode } from "react";
import { api } from "../api";
import { compacto, useDatos } from "../util";

function CambiarClave({ variable, etiqueta, alGuardar }: { variable: string; etiqueta: string; alGuardar: () => void }) {
  const [abierto, setAbierto] = useState(false);
  const [valor, setValor] = useState("");
  const [error, setError] = useState<string | null>(null);
  if (!abierto) return <button className="boton texto" onClick={() => setAbierto(true)}>{etiqueta}</button>;
  return (
    <>
      <form onSubmit={async (e) => {
        e.preventDefault();
        try {
          await api.guardarClaves({ [variable]: valor });
          setAbierto(false);
          setValor("");
          alGuardar();
        } catch (err) {
          setError((err as Error).message);
        }
      }}>
        <input type="password" value={valor} onChange={(e) => setValor(e.target.value)} placeholder={variable} autoComplete="off" required autoFocus />
        <button className="boton">Guardar</button>
        <button type="button" className="boton texto" onClick={() => setAbierto(false)}>Cancelar</button>
      </form>
      {error && <div className="aviso mal">{error}</div>}
    </>
  );
}

function FormR2({ faltan, alGuardar }: { faltan: string[]; alGuardar: () => void }) {
  const [abierto, setAbierto] = useState(false);
  const [valores, setValores] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  if (!abierto) return <button className="boton texto" onClick={() => setAbierto(true)}>{faltan.length ? `Completar (${faltan.length} faltan)` : "Cambiar valores"}</button>;
  const vars = faltan.length ? faltan : ["R2_ENDPOINT", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_URL"];
  return (
    <div style={{ maxWidth: 520, marginTop: 8 }}>
      {vars.map((k) => (
        <label className="campo" key={k}><span><code>{k}</code></span>
          <input type={k.includes("SECRET") || k.includes("KEY") ? "password" : "text"} autoComplete="off" value={valores[k] ?? ""}
            onChange={(e) => setValores({ ...valores, [k]: e.target.value })} />
        </label>
      ))}
      <div className="grupo-botones">
        <button className="boton" onClick={async () => {
          try {
            await api.guardarClaves(valores);
            setAbierto(false);
            setValores({});
            alGuardar();
          } catch (e) {
            setError((e as Error).message);
          }
        }}>Guardar</button>
        <button className="boton texto" onClick={() => setAbierto(false)}>Cancelar</button>
      </div>
      {error && <div className="aviso mal">{error}</div>}
    </div>
  );
}

function Prueba({ probar, exito }: { probar: () => Promise<unknown>; exito: (r: never) => ReactNode }) {
  const [estado, setEstado] = useState<{ ok: boolean; texto: ReactNode } | null>(null);
  const [cargando, setCargando] = useState(false);
  return (
    <div>
      <button className="boton" disabled={cargando} onClick={async () => {
        setCargando(true);
        try {
          setEstado({ ok: true, texto: exito((await probar()) as never) });
        } catch (e) {
          setEstado({ ok: false, texto: (e as Error).message });
        } finally {
          setCargando(false);
        }
      }}>{cargando ? "Probando…" : "Probar conexión"}</button>
      {estado && <div className={`aviso ${estado.ok ? "bien" : "mal"}`} style={{ maxWidth: 340 }}>{estado.texto}</div>}
    </div>
  );
}

export function Conexiones({ pausado, alCambiar }: { pausado: boolean; alCambiar: () => void }) {
  const { datos: c, error, recargar } = useDatos(api.conexiones);
  if (error) return <div className="aviso mal">{error}</div>;
  if (!c) return <div className="cargando">Cargando…</div>;
  const Estado = ({ ok }: { ok: boolean }) => <span className={`estado ${ok ? "bien" : "alerta"}`}>{ok ? "Configurado" : "Falta configurar"}</span>;

  return (
    <>
      <h1>Conexiones</h1>
      <p className="bajada">
        Las claves se guardan en el <code>.env</code> de este computador y nunca salen de él. El panel solo muestra los últimos cuatro caracteres.
      </p>

      <section className="seccion">
        <div className="seccion-cabeza"><h2>Publicación</h2></div>
        <div className="conexion">
          <div><h3>Interruptor</h3><span className={`estado ${pausado ? "mal" : "bien"}`}>{pausado ? "En pausa" : "Activa"}</span></div>
          <p className="meta" style={{ margin: 0 }}>
            En pausa no sale nada, ni siquiera lo que ya aprobaste; también detiene una publicación en curso entre un post y otro.
          </p>
          <button className={`boton${pausado ? " principal" : " peligro"}`} onClick={async () => { await api.pausa(!pausado); alCambiar(); }}>
            {pausado ? "Reanudar publicación" : "Pausar todo"}
          </button>
        </div>
      </section>

      <section className="seccion">
        <div className="seccion-cabeza"><h2>Redes sociales</h2></div>
        <div className="conexion">
          <div><h3>Instagram</h3><Estado ok={c.instagram.configurado} /></div>
          <div>
            <p className="meta" style={{ margin: 0 }}>
              Cuenta profesional por la API oficial de Meta (permisos <code>instagram_basic</code> e <code>instagram_content_publish</code>).
              {c.instagram.token && <> Token actual: <code>{c.instagram.token}</code>.</>} Los pasos para generar el token están en la sección 1 del README.
            </p>
            <CambiarClave variable="IG_ACCESS_TOKEN" etiqueta={c.instagram.configurado ? "Cambiar token" : "Pegar token"} alGuardar={recargar} />
          </div>
          {c.instagram.configurado && <Prueba probar={api.probarInstagram} exito={(r: { usuario: string; id: string }) => <>Conectado como <b>@{r.usuario}</b></>} />}
        </div>
        {c.pendientes.map((p) => (
          <div key={p.red} className="conexion pendiente">
            <h3>{p.nombre}</h3>
            <span>El agente todavía no publica aquí. {p.nota}</span>
          </div>
        ))}
      </section>

      <section className="seccion">
        <div className="seccion-cabeza"><h2>Servicios que usa el agente</h2></div>
        <div className="conexion">
          <div><h3>Claude</h3><Estado ok={c.claude.configurado} /></div>
          <div>
            <p className="meta" style={{ margin: 0 }}>
              Clave de la consola de Claude para Investigador, Estratega, Creador y Revisor. Es un cobro aparte de la suscripción de claude.ai.
              {c.claude.clave && <> Clave actual: <code>{c.claude.clave}</code>.</>}
            </p>
            <CambiarClave variable="ANTHROPIC_API_KEY" etiqueta={c.claude.configurado ? "Cambiar clave" : "Pegar clave"} alGuardar={recargar} />
          </div>
          <span />
        </div>
        <div className="conexion">
          <div><h3>Cloudflare R2</h3><Estado ok={c.r2.configurado} /></div>
          <div>
            <p className="meta" style={{ margin: 0 }}>Instagram descarga las imágenes desde aquí: deben quedar en una URL pública.</p>
            <div className="vars">
              {Object.entries(c.r2.variables).map(([k, ok]) => (
                <span key={k} className={`estado ${ok ? "bien" : "alerta"}`}><code>{k}</code></span>
              ))}
            </div>
            <FormR2 faltan={Object.entries(c.r2.variables).filter(([, ok]) => !ok).map(([k]) => k)} alGuardar={recargar} />
          </div>
          {c.r2.configurado && <Prueba probar={api.probarR2} exito={(r: { url: string }) => <>Imagen de prueba pública en <a href={r.url} target="_blank" rel="noreferrer">R2</a></>} />}
        </div>
      </section>

      <section className="seccion">
        <div className="seccion-cabeza"><h2>Límites de seguridad</h2><span className="meta">Se cambian en el .env</span></div>
        <div className="ficha">
          <dl>
            <dt>Tokens por día</dt><dd>{compacto(c.limites.presupuesto_tokens_dia)} <span className="meta">(PRESUPUESTO_TOKENS_DIA)</span></dd>
            <dt>Posts por día</dt><dd>{c.limites.max_posts_dia} <span className="meta">(MAX_POSTS_DIA)</span></dd>
          </dl>
        </div>
      </section>
    </>
  );
}
