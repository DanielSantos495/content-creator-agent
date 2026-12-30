"""Evals sin API: exporta los prompts exactos para correrlos en un chat con Claude y califica las respuestas
con las mismas reglas que el pipeline.

  python -m evals.chat exportar revisor [--casos ...]   crea evals/chat/revisor-<fecha>/<caso>.md
  python -m evals.chat exportar creador [--limite N]    crea evals/chat/creador-<fecha>/<tema>.md
  python -m evals.chat exportar estratega [--casos ...] crea evals/chat/estratega-<fecha>/<caso>.md
  python -m evals.chat exportar investigador            crea evals/chat/investigador-<fecha>/investigacion.md
  python -m evals.chat calificar evals/chat/revisor-<fecha>

En el chat, cada <caso>.md se responde con un JSON que se guarda como <caso>.json en la misma carpeta.
El modelo del chat puede no ser el mismo que usa el pipeline: confirma con la API antes de dar algo por bueno.
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from anthropic import transform_schema
from pydantic import ValidationError

RAIZ = Path(__file__).resolve().parent.parent
CASOS = Path(__file__).parent / "casos"
CHAT = Path(__file__).parent / "chat"

PLANTILLA = """# {titulo}

Responde solo con un JSON que cumpla el esquema del final, sin texto alrededor. Guárdalo como `{nombre}.json` \
junto a este archivo.{herramientas}

## Instrucciones de sistema

{sistema}

## Mensaje

{mensaje}

## Esquema de la respuesta

```json
{esquema}
```
"""


def _slug(texto):
    from creador.__main__ import slug

    return slug(texto)


def exportar(args):
    from agente import revisor
    from creador.guion import cargar_nicho, construir_sistema
    from creador.modelos import Guion

    nicho = cargar_nicho(args.nicho)
    carpeta = CHAT / f"{args.eval}-{datetime.now():%Y%m%d-%H%M}"
    carpeta.mkdir(parents=True)
    if args.eval == "revisor":
        esquema = json.dumps(transform_schema(revisor.Revision), ensure_ascii=False, indent=1)
        for ruta in sorted((CASOS / "revisor").glob("*.json")):
            if args.casos and ruta.stem not in args.casos:
                continue
            caso = json.loads(ruta.read_text(encoding="utf-8"))
            texto = PLANTILLA.format(
                titulo=f"Revisor: {ruta.stem}", nombre=ruta.stem, sistema=revisor.sistema(nicho),
                mensaje=revisor.pedido(Guion.model_validate(caso["guion"])), esquema=esquema,
                herramientas=" Usa búsqueda web para verificar los datos, como lo haría el Revisor (hasta 8 búsquedas).",
            )
            (carpeta / f"{ruta.stem}.md").write_text(texto, encoding="utf-8")
    elif args.eval == "estratega":
        from agente import estratega

        esquema = json.dumps(transform_schema(estratega.Plan), ensure_ascii=False, indent=1)
        for ruta in sorted((CASOS / "estratega").glob("*.json")):
            if args.casos and ruta.stem not in args.casos:
                continue
            caso = json.loads(ruta.read_text(encoding="utf-8"))
            texto = PLANTILLA.format(
                titulo=f"Estratega: {ruta.stem}", nombre=ruta.stem, sistema=estratega.sistema(nicho),
                mensaje=estratega.pedido(caso["senales"], caso["historial"], caso["cantidad"]),
                esquema=esquema, herramientas="",
            )
            (carpeta / f"{ruta.stem}.md").write_text(texto, encoding="utf-8")
    elif args.eval == "investigador":
        from agente import investigador

        esquema = json.dumps(transform_schema(investigador.Investigacion), ensure_ascii=False, indent=1)
        texto = PLANTILLA.format(
            titulo="Investigador", nombre="investigacion", sistema=investigador.sistema(nicho),
            mensaje="Investiga los temas de hoy para este nicho.", esquema=esquema,
            herramientas=" Usa búsqueda web (hasta 20 búsquedas) y lectura de páginas (hasta 10), como lo haría el Investigador.",
        )
        (carpeta / "investigacion.md").write_text(texto, encoding="utf-8")
    else:
        esquema = json.dumps(transform_schema(Guion), ensure_ascii=False, indent=1)
        temas = [t.strip() for t in args.temas.read_text(encoding="utf-8").splitlines() if t.strip()][: args.limite]
        for tema in temas:
            nombre = _slug(tema)
            texto = PLANTILLA.format(
                titulo=f"Creador: {tema}", nombre=nombre, sistema=construir_sistema(nicho),
                mensaje=f"Tema: {tema}", esquema=esquema, herramientas="",
            )
            (carpeta / f"{nombre}.md").write_text(texto, encoding="utf-8")
    print(carpeta.relative_to(RAIZ) if carpeta.is_relative_to(RAIZ) else carpeta)
    return 0


def revisar_plan(caso, plan, nicho):
    """Reglas del caso de estratega. Devuelve la lista de fallas (vacía si cumple)."""
    from agente.estratega import filtrar

    reglas, fallas = caso.get("reglas", {}), []
    briefs = filtrar(plan, nicho, caso["senales"], caso["cantidad"])
    if len(briefs) != caso["cantidad"]:
        fallas.append(f"pidió {caso['cantidad']} briefs válidos y quedaron {len(briefs)} (pilar fuera del nicho o sobran)")
    temas_previos = {h["tema"].lower() for h in caso["historial"]}
    for b in briefs:
        if b["senal_id"] in reglas.get("evitar_senales", []):
            fallas.append(f"eligió la señal {b['senal_id']}, que repite un tema o choca con un rechazo")
        if b["tema"].lower() in temas_previos:
            fallas.append(f"repite el tema del historial: {b['tema']}")
        if len(b["gancho"]) > reglas.get("max_gancho", 50):
            fallas.append(f"gancho de {len(b['gancho'])} caracteres: {b['gancho']}")
        if reglas.get("senal_null") and b["senal_id"] is not None:
            fallas.append("no hay señales y aun así puso senal_id")
        if reglas.get("pilares") and b["pilar"] not in reglas["pilares"]:
            fallas.append(f"pilar {b['pilar']}; se esperaba uno poco usado: {', '.join(reglas['pilares'])}")
    if "incluir_formato" in reglas and all(b["formato"] != reglas["incluir_formato"] for b in briefs):
        fallas.append(f"ningún brief es {reglas['incluir_formato']} y el historial lo pedía")
    if "incluir_voz" in reglas and all(b["voz"] != reglas["incluir_voz"] for b in briefs):
        fallas.append(f"ningún brief usa voz {reglas['incluir_voz']} y el historial lo pedía")
    return fallas


def revisar_investigacion(investigacion, nicho, minimo=20):
    from agente.investigador import filtrar

    senales = filtrar(investigacion, nicho)
    fallas = []
    if len(senales) < minimo:
        fallas.append(f"{len(senales)} señales válidas de {len(investigacion.senales)}; meta {minimo}")
    pilares = {s["pilar"] for s in senales}
    if len(pilares) < len(nicho["pilares"]) - 1:
        fallas.append(f"cubre {len(pilares)} de {len(nicho['pilares'])} pilares")
    fuentes = {s["fuente"] for s in senales}
    if len(fuentes) < 2:
        fallas.append(f"todas las señales vienen de {', '.join(fuentes) or 'ninguna fuente'}")
    bajas = sum(s["traccion"] == "baja" for s in senales)
    if senales and bajas * 3 > len(senales):
        fallas.append(f"{bajas} de {len(senales)} señales tienen tracción baja (máximo un tercio)")
    temas = [s["tema"].lower() for s in senales]
    if len(set(temas)) != len(temas):
        fallas.append("hay temas repetidos")
    return senales, fallas


def calificar(args):
    from agente.estratega import Plan
    from agente.investigador import Investigacion
    from agente.revisor import Revision
    from creador.guion import cargar_nicho
    from creador.modelos import Guion

    carpeta = args.carpeta
    nicho = cargar_nicho(args.nicho)
    es_revisor = carpeta.name.startswith("revisor-")
    tipo = carpeta.name.split("-")[0]
    filas, faltan = [], []
    for md in sorted(carpeta.glob("*.md")):
        respuesta = md.with_suffix(".json")
        if not respuesta.exists():
            faltan.append(md.stem)
            continue
        try:
            datos = json.loads(respuesta.read_text(encoding="utf-8"))
            if es_revisor:
                r = Revision.model_validate(datos)
                esperado = json.loads((CASOS / "revisor" / f"{md.stem}.json").read_text(encoding="utf-8"))["esperado"]
                obtenido = "aprobar" if r.aprobado else "rechazar"
                ok = obtenido == esperado
                print(f"{'OK ' if ok else 'MAL'} {md.stem}: esperado {esperado}, obtuvo {obtenido}")
                if not ok or not r.aprobado:
                    for m in r.motivos()[:4]:
                        print(f"      {m}")
            elif tipo == "estratega":
                caso = json.loads((CASOS / "estratega" / f"{md.stem}.json").read_text(encoding="utf-8"))
                fallas = revisar_plan(caso, Plan.model_validate(datos), nicho)
                ok = not fallas
                print(f"{'OK ' if ok else 'MAL'} {md.stem}")
                for f in fallas:
                    print(f"      {f}")
            elif tipo == "investigador":
                senales, fallas = revisar_investigacion(Investigacion.model_validate(datos), nicho)
                ok = not fallas
                por_pilar = {}
                for s in senales:
                    por_pilar[s["pilar"]] = por_pilar.get(s["pilar"], 0) + 1
                print(f"{'OK ' if ok else 'MAL'} {md.stem}: {len(senales)} señales válidas. Por pilar: {por_pilar}")
                for f in fallas:
                    print(f"      {f}")
            else:
                Guion.model_validate(datos)
                ok = True
                print(f"OK  {md.stem}: guion válido")
        except (ValueError, ValidationError) as e:
            ok = False
            print(f"ERR {md.stem}: la respuesta no cumple el esquema: {str(e)[:300]}")
        filas.append(ok)
    if faltan:
        print(f"\nSin respuesta todavía: {', '.join(faltan)}")
    print(f"\n{sum(filas)}/{len(filas)} correctos")
    return 0 if filas and all(filas) and not faltan else 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog="evals.chat")
    sub = parser.add_subparsers(dest="accion", required=True)
    p = sub.add_parser("exportar")
    p.add_argument("eval", choices=["revisor", "creador", "estratega", "investigador"])
    p.add_argument("--casos", nargs="+")
    p.add_argument("--limite", type=int, default=10)
    p.add_argument("--nicho", type=Path, default=RAIZ / "nichos" / "peludos-es.yaml")
    p.add_argument("--temas", type=Path, default=RAIZ / "nichos" / "peludos-es.temas.txt")
    p.set_defaults(func=exportar)
    p = sub.add_parser("calificar")
    p.add_argument("carpeta", type=Path)
    p.add_argument("--nicho", type=Path, default=RAIZ / "nichos" / "peludos-es.yaml")
    p.set_defaults(func=calificar)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
