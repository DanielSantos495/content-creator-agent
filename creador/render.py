"""Puente con la plantilla React (visual/): guion -> slide-1.jpg, slide-2.jpg..."""

import json
import shutil
import subprocess
from pathlib import Path

from creador.guion import CreadorError

VISUAL = Path(__file__).resolve().parent.parent / "visual"


def renderizar(guion, nicho, carpeta):
    """Llama a la plantilla React (visual/) y deja slide-1.jpg, slide-2.jpg... en la carpeta."""
    npm = shutil.which("npm")
    if not npm or not (VISUAL / "node_modules").exists():
        raise CreadorError("Falta instalar la parte visual: cd visual && npm install")
    for viejo in carpeta.glob("slide-*.jpg"):
        viejo.unlink()
    entrada = json.dumps({"guion": guion.model_dump(), "estilo": nicho["estilo_visual"]}, ensure_ascii=False)
    r = subprocess.run(
        [npm, "run", "--silent", "render", "--", str(carpeta.resolve())],
        cwd=VISUAL, input=entrada, text=True, encoding="utf-8", capture_output=True,
    )
    if r.returncode:
        raise CreadorError(f"Falló el render:\n{r.stderr.strip()}")
