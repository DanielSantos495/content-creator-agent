"""Uso: python -m panel [--demo] [--puerto 8600] [--host 0.0.0.0]. Abre el panel en http://127.0.0.1:8600.

Fuera de 127.0.0.1 (por ejemplo en Railway) exige PANEL_CLAVE de al menos 12 caracteres.
"""

import argparse
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m panel", description="Panel de administración del agente")
    parser.add_argument("--puerto", type=int, default=int(os.environ.get("PORT", 8600)))
    parser.add_argument("--host", default=os.environ.get("PANEL_HOST", "127.0.0.1"))
    parser.add_argument("--demo", action="store_true", help="usa datos/demo.db con métricas simuladas (la crea si no existe)")
    parser.add_argument("--rehacer-demo", action="store_true", help="vuelve a crear la base de demostración")
    args = parser.parse_args(argv)
    load_dotenv(RAIZ / ".env")

    if args.demo or args.rehacer_demo:
        from panel import demo

        ruta = RAIZ / "datos" / "demo.db"
        if args.rehacer_demo or not ruta.exists():
            from creador.render import renderizar

            print("Creando datos de demostración (renderiza 8 carruseles de ejemplo)...")
            demo.crear(ruta, RAIZ / "nichos" / "peludos-es.yaml", RAIZ / "datos" / "demo-salida", render=renderizar)
        # En demo, el nicho también es una copia: probar el editor no cambia el nicho real.
        copia = RAIZ / "datos" / "demo" / "peludos-es.yaml"
        if args.rehacer_demo or not copia.exists():
            copia.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(RAIZ / "nichos" / "peludos-es.yaml", copia)
        os.environ["PANEL_DB"] = str(ruta)
        os.environ["PANEL_NICHO"] = str(copia)
        os.environ["PANEL_DEMO"] = "1"

    import uvicorn

    from panel.api import WEB, config_desde_entorno, crear_app
    from panel.seguridad import MIN_LARGO

    if not WEB.exists():
        print("Falta compilar la interfaz: cd panel/web && npm install && npm run build", file=sys.stderr)
        return 1
    config = config_desde_entorno()
    local = args.host in ("127.0.0.1", "localhost", "::1")
    if not local and not config.clave:
        print("Para escuchar fuera de 127.0.0.1 define PANEL_CLAVE (el panel no queda abierto sin contraseña).", file=sys.stderr)
        return 1
    if config.clave and len(config.clave) < MIN_LARGO:
        print(f"PANEL_CLAVE debe tener al menos {MIN_LARGO} caracteres.", file=sys.stderr)
        return 1
    if not config.nicho.exists():
        # Primera vez en un volumen vacío: parte del nicho del repo. Lo editado en el panel queda en el volumen.
        config.nicho.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(RAIZ / "nichos" / config.nicho.name, config.nicho)
    app = crear_app(config)
    app.state.agenda.iniciar()
    print(f"Panel en http://{args.host}:{args.puerto}  (Ctrl+C para cerrar)", flush=True)
    uvicorn.run(app, host=args.host, port=args.puerto, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
