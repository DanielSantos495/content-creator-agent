import { useEffect, useState, type ReactNode } from "react";
import { api, SESION_VENCIDA } from "./api";
import { IconoAgente, IconoCalendario, IconoConexiones, IconoHoy, IconoNicho, IconoPanel, IconoResultados, IconoSalir } from "./componentes/Iconos";
import { EnLaNube, useDatos, useRuta } from "./util";
import { Agente } from "./vistas/Agente";
import { Calendario } from "./vistas/Calendario";
import { Conexiones } from "./vistas/Conexiones";
import { Hoy } from "./vistas/Hoy";
import { Ingreso } from "./vistas/Ingreso";
import { Nicho } from "./vistas/Nicho";
import { Post } from "./vistas/Post";
import { Resultados } from "./vistas/Resultados";

type Seccion = { ruta: string; nombre: string; icono: ReactNode };
const GRUPOS: { titulo: string | null; secciones: Seccion[] }[] = [
  {
    titulo: null,
    secciones: [
      { ruta: "hoy", nombre: "Bandeja de hoy", icono: <IconoHoy /> },
      { ruta: "calendario", nombre: "Calendario", icono: <IconoCalendario /> },
      { ruta: "resultados", nombre: "Resultados", icono: <IconoResultados /> },
      { ruta: "agente", nombre: "Agente", icono: <IconoAgente /> },
    ],
  },
  {
    titulo: "Configuración",
    secciones: [
      { ruta: "nicho", nombre: "Nicho y prompts", icono: <IconoNicho /> },
      { ruta: "conexiones", nombre: "Conexiones", icono: <IconoConexiones /> },
    ],
  },
];

/** Pide la contraseña cuando el panel la exige (en la nube) y la sesión no está abierta o venció. */
export function App() {
  const [sesion, setSesion] = useState<"cargando" | "fuera" | "dentro">("cargando");
  const [error, setError] = useState<string | null>(null);
  const revisar = () =>
    api.sesion()
      .then((s) => { setError(null); setSesion(s.requiere && !s.autenticado ? "fuera" : "dentro"); })
      .catch((e: Error) => setError(e.message));
  useEffect(() => {
    revisar();
    const vencida = () => setSesion("fuera");
    window.addEventListener(SESION_VENCIDA, vencida);
    return () => window.removeEventListener(SESION_VENCIDA, vencida);
  }, []);

  if (error) return <main className="ingreso"><div className="aviso mal">No se pudo abrir el panel: {error}</div></main>;
  if (sesion === "cargando") return null;
  if (sesion === "fuera") return <Ingreso alEntrar={() => setSesion("dentro")} />;
  return <Panel alSalir={async () => { await api.salir().catch(() => {}); setSesion("fuera"); }} />;
}

function Panel({ alSalir }: { alSalir: () => void }) {
  const [ruta] = useRuta();
  const { datos: r, recargar } = useDatos(api.resumen);
  const [plegado, setPlegado] = useState(() => localStorage.getItem("panel-plegado") === "1");
  useEffect(() => localStorage.setItem("panel-plegado", plegado ? "1" : "0"), [plegado]);
  const seccion = ruta[0] === "post" ? "" : ruta[0];
  const cuenta = r?.nicho.replace(/-es$/, "") ?? "cuenta";
  const pausar = async () => { if (r) { await api.pausa(!r.pausado); recargar(); } };

  let vista;
  if (ruta[0] === "post" && ruta[1]) vista = <Post id={Number(ruta[1])} cuenta={cuenta} alCambiar={recargar} />;
  else if (seccion === "calendario") vista = <Calendario />;
  else if (seccion === "resultados") vista = <Resultados />;
  else if (seccion === "agente") vista = <Agente />;
  else if (seccion === "nicho") vista = <Nicho />;
  else if (seccion === "conexiones") vista = <Conexiones pausado={!!r?.pausado} alCambiar={recargar} />;
  else vista = <Hoy alCambiar={recargar} />;

  return (
    <EnLaNube.Provider value={!!r?.nube}>
    <div className={`marco${plegado ? " plegado" : ""}`}>
      <nav className="lateral" aria-label="Secciones">
        <div className="lateral-cabeza">
          <div className="espacio" title={`Cuenta de Instagram @${cuenta}`}>
            <span className="espacio-logo">{cuenta.slice(0, 1).toUpperCase()}</span>
            <span className="espacio-texto"><b>{cuenta}</b><small>Instagram · agente diario</small></span>
          </div>
          <button className="icono-boton" onClick={() => setPlegado(!plegado)} aria-label={plegado ? "Mostrar barra lateral" : "Ocultar barra lateral"} title={plegado ? "Mostrar barra" : "Ocultar barra"}>
            <IconoPanel />
          </button>
        </div>

        {GRUPOS.map((g) => (
          <div className="grupo-nav" key={g.titulo ?? "principal"}>
            {g.titulo && <p className="grupo-titulo">{g.titulo}</p>}
            <ul className="pestanas">
              {g.secciones.map((s) => {
                const cuantos = s.ruta === "hoy" ? r?.por_aprobar : s.ruta === "calendario" ? r?.estados.aprobado : undefined;
                return (
                  <li key={s.ruta}>
                    <a href={`#/${s.ruta}`} aria-current={seccion === s.ruta ? "page" : undefined} title={plegado ? s.nombre : undefined}>
                      <span className="icono">{s.icono}</span>
                      <span className="nombre">{s.nombre}</span>
                      {!!cuantos && <span className={`cuenta${s.ruta === "hoy" ? " atencion" : ""}`}>{cuantos}</span>}
                    </a>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}

        {r && (
          <div className="lateral-pie">
            <label className="interruptor" title="Interruptor de emergencia: en pausa no se publica nada">
              <span className="interruptor-texto">
                <b>Publicación</b>
                <small>{r.pausado ? "En pausa" : "Activa"}</small>
              </span>
              <input type="checkbox" role="switch" checked={!r.pausado} onChange={pausar} aria-label="Publicación activa" />
              <span className="riel" aria-hidden><span /></span>
            </label>
            {r.nube && (
              <button className="salir" onClick={alSalir} title="Cerrar sesión">
                <span className="icono"><IconoSalir /></span>
                <span className="nombre">Cerrar sesión</span>
              </button>
            )}
          </div>
        )}
      </nav>

      <main className="hoja">
        <div className="hoja-interior">
          {r?.demo && (
            <div className="franja-demo">
              <b>Datos de demostración.</b> Métricas e historial simulados. La base y el nicho son copias: lo que cambies aquí no toca los reales.
            </div>
          )}
          {r?.pausado && (
            <div className="franja-pausa">
              <span><b>Publicación en pausa.</b> No sale nada, ni siquiera lo aprobado.</span>
              <button className="boton claro" onClick={pausar}>Reanudar</button>
            </div>
          )}
          {vista}
        </div>
      </main>
    </div>
    </EnLaNube.Provider>
  );
}
