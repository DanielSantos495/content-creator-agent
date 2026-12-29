"""Puente con la plantilla React (visual/): guion -> slide-1.jpg, slide-2.jpg..."""

import json
import shutil
import subprocess
from pathlib import Path

from creador.diseno import elegir_diseno, estilo_para_render
from creador.guion import CreadorError
from creador.modelos import Diseno

VISUAL = Path(__file__).resolve().parent.parent / "visual"


def renderizar(guion, nicho, carpeta):
    """Llama a la plantilla React (visual/) y deja slide-1.jpg, slide-2.jpg... en la carpeta."""
    npm = shutil.which("npm")
    if not npm or not (VISUAL / "node_modules").exists():
        raise CreadorError("Falta instalar la parte visual: cd visual && npm install")
    for viejo in carpeta.glob("slide-*.jpg"):
        viejo.unlink()
    estilo = nicho["estilo_visual"]
    if guion.diseno is None:
        # Sin diseño asignado (pruebas o CLI): uno fijo por título, para que volver a renderizar dé lo mismo.
        guion.diseno = Diseno(**elegir_diseno(estilo, semilla=guion.slides[0].titulo))
    diseno = guion.diseno.model_dump()
    entrada = json.dumps({"guion": guion.model_dump(), "estilo": estilo_para_render(estilo, diseno)}, ensure_ascii=False)
    r = subprocess.run(
        [npm, "run", "--silent", "render", "--", str(carpeta.resolve())],
        cwd=VISUAL, input=entrada, text=True, encoding="utf-8", capture_output=True,
    )
    if r.returncode:
        raise CreadorError(f"Falló el render:\n{r.stderr.strip()}")
