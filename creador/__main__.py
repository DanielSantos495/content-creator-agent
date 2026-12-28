"""Uso: python -m creador "tema" | --temas archivo.txt | --render guion.json"""

import argparse
import re
import sys
import unicodedata
from pathlib import Path

import anthropic
from dotenv import load_dotenv
from pydantic import ValidationError

from creador.guion import CreadorError, cargar_nicho, crear_guion
from creador.modelos import Guion
from creador.render import renderizar

RAIZ = Path(__file__).resolve().parent.parent


def slug(texto):
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plano).strip("-")[:60] or "carrusel"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="creador", description="Crea carruseles a partir de temas.")
    fuente = parser.add_mutually_exclusive_group(required=True)
    fuente.add_argument("tema", nargs="?", help="tema del carrusel")
    fuente.add_argument("--temas", type=Path, help="archivo con un tema por línea")
    fuente.add_argument("--render", type=Path, help="guion.json editado a mano que se quiere volver a renderizar")
    parser.add_argument("--nicho", type=Path, default=RAIZ / "nichos" / "peludos-es.yaml")
    parser.add_argument("--salida", type=Path, default=RAIZ / "salida")
    args = parser.parse_args(argv)

    load_dotenv(RAIZ / ".env")
    nicho = cargar_nicho(args.nicho)
    if args.render:
        try:
            guion = Guion.model_validate_json(args.render.read_text(encoding="utf-8"))
            renderizar(guion, nicho, args.render.parent)
        except (CreadorError, ValidationError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print(args.render.parent)
        return 0

    temas = [args.tema]
    if args.temas:
        temas = [t.strip() for t in args.temas.read_text(encoding="utf-8").splitlines() if t.strip()]
    fallidos = 0
    for tema in temas:
        carpeta = args.salida / slug(tema)
        try:
            guion = crear_guion(tema, nicho)
            carpeta.mkdir(parents=True, exist_ok=True)
            (carpeta / "guion.json").write_text(guion.model_dump_json(indent=2), encoding="utf-8")
            renderizar(guion, nicho, carpeta)
        except (anthropic.AuthenticationError, TypeError) as e:
            # El SDK lanza TypeError cuando no encuentra ninguna credencial.
            if isinstance(e, TypeError) and "authentication" not in str(e):
                raise
            print("Falta ANTHROPIC_API_KEY en .env o no es válida.", file=sys.stderr)
            return 1
        except (CreadorError, anthropic.APIError) as e:
            print(f"Error en «{tema}»: {e}", file=sys.stderr)
            fallidos += 1
            continue
        print(carpeta)
        for dato in guion.datos_por_verificar:
            print(f"  verificar: {dato}")
    return 1 if fallidos else 0


if __name__ == "__main__":
    sys.exit(main())
