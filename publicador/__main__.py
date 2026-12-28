"""Uso: python -m publicador --imagen URL --caption TEXTO [--alt TEXTO] [--verificar]"""

import argparse
import os
import sys

from dotenv import load_dotenv

from publicador.instagram import (
    VERSION_POR_DEFECTO,
    Instagram,
    InstagramError,
    validar_imagen,
    validar_textos,
)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="publicador", description="Publica una imagen en Instagram.")
    parser.add_argument("--imagen", required=True, help="URL pública https:// de un JPEG")
    parser.add_argument("--caption", required=True, help="texto del post")
    parser.add_argument("--alt", help="texto alternativo de la imagen")
    parser.add_argument("--verificar", action="store_true", help="revisa token e imagen sin publicar")
    args = parser.parse_args(argv)

    load_dotenv(".env")
    token = os.environ.get("IG_ACCESS_TOKEN", "").strip()
    if not token:
        print("Falta IG_ACCESS_TOKEN. Copia .env.example como .env y pega ahí el token.", file=sys.stderr)
        return 1

    ig = Instagram(token, os.environ.get("IG_API_VERSION") or VERSION_POR_DEFECTO)
    try:
        validar_textos(args.caption, args.alt)
        validar_imagen(args.imagen)
        cuenta = ig.cuenta()
        print(f"Cuenta: @{cuenta['username']}")
        if args.verificar:
            print("Token e imagen correctos. No se publicó nada.")
            return 0
        contenedor = ig.crear_contenedor(cuenta["user_id"], args.imagen, args.caption, args.alt)
        print(f"Contenedor {contenedor} creado; esperando a Instagram...")
        ig.esperar_contenedor(contenedor)
        media_id = ig.publicar_contenedor(cuenta["user_id"], contenedor)
        print(f"Publicado. ID: {media_id}")
    except InstagramError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    try:
        print(ig.permalink(media_id))
    except InstagramError as e:
        print(f"El post salió, pero no se pudo leer su enlace: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
