import { useState } from "react";
import { api } from "../api";

export function Ingreso({ alEntrar }: { alEntrar: () => void }) {
  const [clave, setClave] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  return (
    <main className="ingreso">
      <form
        className="ingreso-tarjeta"
        onSubmit={async (e) => {
          e.preventDefault();
          setEnviando(true);
          setError(null);
          try {
            await api.entrar(clave);
            alEntrar();
          } catch (err) {
            setError((err as Error).message);
            setClave("");
          } finally {
            setEnviando(false);
          }
        }}
      >
        <span className="espacio-logo" aria-hidden>P</span>
        <h1>Panel de peludos</h1>
        <p className="meta">Escribe la contraseña del panel para entrar.</p>
        <label className="campo">
          <span>Contraseña</span>
          <input type="password" value={clave} onChange={(e) => setClave(e.target.value)} autoComplete="current-password" required autoFocus />
        </label>
        {error && <div className="aviso mal" role="alert">{error}</div>}
        <button className="boton principal" disabled={enviando || !clave}>{enviando ? "Entrando…" : "Entrar"}</button>
      </form>
    </main>
  );
}
