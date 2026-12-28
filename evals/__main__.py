"""Evals con llamadas reales a Claude. Cuestan dinero: hay que pasar --confirmo-costo.

  python -m evals revisor --confirmo-costo       ¿el Revisor rechaza lo malo y aprueba lo bueno?
  python -m evals revisor --confirmo-costo --casos bueno-gato-aburrido   solo algunos casos
  python -m evals creador --confirmo-costo       guiones de nichos/<nicho>.temas.txt, calificados por el Revisor
  python -m evals investigador --confirmo-costo  ¿encuentra 20 señales útiles con fuente?

Cada corrida guarda el detalle en evals/resultados/<fecha>-<eval>.json para comparar cambios de prompt.
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
CASOS = Path(__file__).parent / "casos"
RESULTADOS = Path(__file__).parent / "resultados"


def eval_revisor(claude, nicho, args):
    from agente.revisor import revisar
    from creador.modelos import Guion

    filas = []
    for ruta in sorted((CASOS / "revisor").glob("*.json")):
        if args.casos and ruta.stem not in args.casos:
            continue
        caso = json.loads(ruta.read_text(encoding="utf-8"))
        r = revisar(claude, nicho, Guion.model_validate(caso["guion"]))
        obtenido = "aprobar" if r.aprobado else "rechazar"
        ok = obtenido == caso["esperado"]
        print(f"{'OK ' if ok else 'MAL'} {ruta.stem}: esperado {caso['esperado']}, obtuvo {obtenido}")
        filas.append({"caso": ruta.stem, "ok": ok, "revision": r.model_dump()})
    aciertos = sum(f["ok"] for f in filas)
    print(f"\nRevisor: {aciertos}/{len(filas)} correctos")
    return filas, aciertos == len(filas)


def eval_creador(claude, nicho, args):
    from agente.revisor import revisar
    from creador.guion import crear_guion

    temas = [t.strip() for t in args.temas.read_text(encoding="utf-8").splitlines() if t.strip()][: args.limite]
    filas = []
    for tema in temas:
        try:
            guion = crear_guion(tema, nicho, cliente=claude.cliente, registro=lambda r: claude.registrar("creador", r))
            r = revisar(claude, nicho, guion)
            filas.append({"tema": tema, "aprobado": r.aprobado, "guion": guion.model_dump(), "revision": r.model_dump()})
            notas = " ".join(f"{c.nombre[:4]}={c.puntaje}" for c in r.criterios)
            print(f"{'OK ' if r.aprobado else 'NO '} {tema}  [{notas}]")
        except Exception as e:
            filas.append({"tema": tema, "aprobado": False, "error": str(e)})
            print(f"ERR {tema}: {e}")
    aprobados = sum(f["aprobado"] for f in filas)
    print(f"\nCreador: {aprobados}/{len(filas)} aprobados por el Revisor (meta: 70%)")
    return filas, aprobados >= 0.7 * len(filas)


def eval_investigador(claude, nicho, args):
    from agente.investigador import investigar

    senales = investigar(claude, nicho)
    por_pilar = {}
    for s in senales:
        por_pilar[s["pilar"]] = por_pilar.get(s["pilar"], 0) + 1
        print(f"- [{s['fuente']}] {s['tema']}\n  {s['url']}")
    print(f"\nInvestigador: {len(senales)} señales válidas (meta: 20). Por pilar: {por_pilar}")
    return senales, len(senales) >= 20


def main(argv=None):
    parser = argparse.ArgumentParser(prog="evals")
    parser.add_argument("eval", choices=["revisor", "creador", "investigador"])
    parser.add_argument("--confirmo-costo", action="store_true", help="estas evals llaman a la API y cuestan dinero")
    parser.add_argument("--nicho", type=Path, default=RAIZ / "nichos" / "peludos-es.yaml")
    parser.add_argument("--temas", type=Path, default=RAIZ / "nichos" / "peludos-es.temas.txt")
    parser.add_argument("--casos", nargs="+", help="solo estos casos del revisor, por nombre (ej. bueno-perro-bostezo)")
    parser.add_argument("--limite", type=int, default=10, help="máximo de temas en la eval del creador")
    args = parser.parse_args(argv)
    if not args.confirmo_costo:
        parser.error("estas evals llaman a Claude y cuestan dinero; agrega --confirmo-costo")

    load_dotenv(RAIZ / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        parser.error("falta ANTHROPIC_API_KEY en .env")
    from agente.db import Base
    from agente.llm import Claude
    from creador.guion import cargar_nicho

    db = Base(":memory:")
    claude = Claude(db, 10**9)
    fn = {"revisor": eval_revisor, "creador": eval_creador, "investigador": eval_investigador}[args.eval]
    filas, paso = fn(claude, cargar_nicho(args.nicho), args)
    RESULTADOS.mkdir(exist_ok=True)
    archivo = RESULTADOS / f"{datetime.now():%Y%m%d-%H%M}-{args.eval}.json"
    archivo.write_text(json.dumps({"tokens": db.tokens_hoy(), "paso": paso, "filas": filas}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Tokens: {db.tokens_hoy():,}. Detalle en {archivo.relative_to(RAIZ)}")
    return 0 if paso else 1


if __name__ == "__main__":
    sys.exit(main())
