import { api } from "./api";
import { useDatos, useRuta } from "./util";
import { Agente } from "./vistas/Agente";
import { Calendario } from "./vistas/Calendario";
import { Conexiones } from "./vistas/Conexiones";
import { Hoy } from "./vistas/Hoy";
import { Nicho } from "./vistas/Nicho";
import { Post } from "./vistas/Post";
import { Resultados } from "./vistas/Resultados";

const SECCIONES = [
  { ruta: "hoy", nombre: "Hoy" },
  { ruta: "calendario", nombre: "Calendario" },
  { ruta: "resultados", nombre: "Resultados" },
  { ruta: "agente", nombre: "Agente" },
  { ruta: "nicho", nombre: "Nicho y prompts" },
  { ruta: "conexiones", nombre: "Conexiones" },
];

export function App() {
  const [ruta] = useRuta();
  const { datos: r, recargar } = useDatos(api.resumen);
  const seccion = ruta[0] === "post" ? "" : ruta[0];
  const cuenta = r?.nicho.replace(/-es$/, "") ?? "cuenta";

  let vista;
  if (ruta[0] === "post" && ruta[1]) vista = <Post id={Number(ruta[1])} cuenta={cuenta} alCambiar={recargar} />;
  else if (seccion === "calendario") vista = <Calendario />;
  else if (seccion === "resultados") vista = <Resultados />;
  else if (seccion === "agente") vista = <Agente />;
  else if (seccion === "nicho") vista = <Nicho />;
  else if (seccion === "conexiones") vista = <Conexiones pausado={!!r?.pausado} alCambiar={recargar} />;
  else vista = <Hoy alCambiar={recargar} />;

  return (
    <div className="marco">
      <nav className="lateral" aria-label="Secciones">
        <div className="marca">
          <b>{cuenta}</b>
          <span>Panel del agente</span>
        </div>
        <ul className="pestanas">
          {SECCIONES.map((s) => {
            const cuenta = s.ruta === "hoy" ? r?.por_aprobar : s.ruta === "calendario" ? r?.estados.aprobado : undefined;
            return (
              <li key={s.ruta}>
                <a href={`#/${s.ruta}`} aria-current={seccion === s.ruta ? "page" : undefined}>
                  {s.nombre}
                  {!!cuenta && <span className={`cuenta${s.ruta === "hoy" ? " atencion" : ""}`} title={s.ruta === "hoy" ? "Por aprobar" : "Programados"}>{cuenta}</span>}
                </a>
              </li>
            );
          })}
        </ul>
        {r && (
          <div className="interruptor-lateral">
            <p>Publicación <strong>{r.pausado ? "en pausa" : "activa"}</strong></p>
            <button className={`boton${r.pausado ? " principal" : ""}`} onClick={async () => { await api.pausa(!r.pausado); recargar(); }}>
              {r.pausado ? "Reanudar" : "Pausar todo"}
            </button>
          </div>
        )}
      </nav>
      <main className="hoja">
        <div className="hoja-interior">
          {r?.demo && (
            <div className="franja-demo">
              <b>Datos de demostración.</b> Las métricas y el historial son simulados para ver el panel funcionando. La base y el nicho son copias: lo que cambies aquí no toca los reales.
              Abre el panel sin <code>--demo</code> para ver la cuenta de verdad.
            </div>
          )}
          {r?.pausado && (
            <div className="franja-pausa">
              <span><b>Publicación en pausa.</b> No sale nada, ni siquiera lo aprobado.</span>
              <button className="boton" style={{ borderColor: "var(--hoja)", color: "var(--hoja)" }} onClick={async () => { await api.pausa(false); recargar(); }}>Reanudar</button>
            </div>
          )}
          {vista}
        </div>
      </main>
    </div>
  );
}
