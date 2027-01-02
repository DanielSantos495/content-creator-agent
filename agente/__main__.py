"""Uso: python -m agente <comando>. Ejecuta «python -m agente -h» para ver los comandos."""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from creador.guion import cargar_nicho

RAIZ = Path(__file__).resolve().parent.parent
PRESUPUESTO_POR_DEFECTO = 2_000_000
MAX_POSTS_DIA_POR_DEFECTO = 3


def _base(args):
    from agente.db import Base

    return Base(args.db)


def _claude(db):
    from agente.llm import Claude

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Falta ANTHROPIC_API_KEY en .env.")
    return Claude(db, int(os.environ.get("PRESUPUESTO_TOKENS_DIA", PRESUPUESTO_POR_DEFECTO)))


def _nombre(args):
    return args.nicho.stem


def _fecha(texto):
    """Acepta 2026-12-30 18:00 en hora local del computador."""
    try:
        return datetime.strptime(texto, "%Y-%m-%d %H:%M").astimezone()
    except ValueError:
        raise argparse.ArgumentTypeError("usa el formato \"AAAA-MM-DD HH:MM\"") from None


def cmd_diario(args):
    from agente import pipeline

    db = _base(args)
    informe = pipeline.diario(db, _claude(db), cargar_nicho(args.nicho), _nombre(args), args.salida, args.cantidad)
    print(f"Señales nuevas: {informe.senales_nuevas}")
    for i in informe.en_cola:
        print(f"En cola para aprobar: post {i} -> {db.post(i)['carpeta']}")
    for i in informe.descartados:
        print(f"Descartado por el Revisor: post {i}")
    for i, e in informe.errores:
        print(f"Error en post {i}: {e}", file=sys.stderr)
    print(f"Tokens usados hoy: {db.tokens_hoy():,}")
    return 1 if informe.errores else 0


def cmd_investigar(args):
    from agente.investigador import investigar

    db = _base(args)
    senales = investigar(_claude(db), cargar_nicho(args.nicho))
    nuevas = db.guardar_senales(_nombre(args), senales)
    for s in senales:
        print(f"- [{s['pilar']}] {s['tema']}\n  {s['url']}")
    print(f"{len(senales)} señales, {nuevas} nuevas.")
    return 0


def cmd_cola(args):
    db = _base(args)
    posts = db.posts(_nombre(args), ["revisado", "aprobado", "revisar_manual", "error"])
    if not posts:
        print("No hay posts en la cola.")
    for p in posts:
        hora = f" para {p['programado_para']}" if p["programado_para"] else ""
        print(f"{p['id']:>4}  {p['estado']:<14} {p['formato']:<10} {p['tema']}{hora}")
        if p["carpeta"]:
            print(f"      {p['carpeta']}")
    return 0


def cmd_ver(args):
    db = _base(args)
    p = db.post(args.id)
    if not p:
        print(f"No existe el post {args.id}.", file=sys.stderr)
        return 1
    print(f"Post {p['id']} ({p['estado']}, {p['formato']}): {p['tema']}")
    if p["guion"]:
        g = json.loads(p["guion"])
        for i, s in enumerate(g["slides"], 1):
            print(f"  {i}. {s['titulo']} | {s['texto']}")
        print(f"\nCaption:\n{g['caption']}\n{' '.join(g['hashtags'])}")
    if p["revision"]:
        r = json.loads(p["revision"])
        print("\nRevisor:")
        for c in r["criterios"]:
            print(f"  {c['nombre']}: {c['puntaje']}/5  {c['comentario']}")
        for d in r["datos"]:
            print(f"  [{d['veredicto']}] {d['afirmacion']}  {d.get('fuente') or ''}")
    for campo in ("motivo_rechazo", "error", "permalink"):
        if p[campo]:
            print(f"\n{campo}: {p[campo]}")
    return 0


def cmd_aprobar(args):
    from agente.pipeline import aprobar

    aprobar(_base(args), args.id, args.para)
    print(f"Post {args.id} aprobado" + (f" para {args.para:%Y-%m-%d %H:%M}." if args.para else "; sale en la próxima publicación."))
    return 0


def cmd_rechazar(args):
    from agente.pipeline import rechazar

    rechazar(_base(args), args.id, args.motivo)
    print(f"Post {args.id} descartado. El Estratega tendrá en cuenta el motivo.")
    return 0


def cmd_rehacer(args):
    from agente.pipeline import rehacer_render

    rehacer_render(_base(args), cargar_nicho(args.nicho), args.id)
    print(f"Post {args.id} renderizado de nuevo con el guion editado.")
    return 0


def cmd_publicar(args):
    from agente.almacenamiento import R2
    from agente.pipeline import publicar

    db = _base(args)
    hechos = publicar(
        db, _nombre(args), _instagram(), R2(),
        int(os.environ.get("MAX_POSTS_DIA", MAX_POSTS_DIA_POR_DEFECTO)),
    )
    for i, enlace in hechos:
        print(f"Publicado post {i}: {enlace or 'revisa el perfil'}")
    if not hechos:
        print("Nada para publicar ahora.")
    pendientes = db.posts(_nombre(args), ["revisar_manual"])
    for p in pendientes:
        print(f"Revisa a mano el post {p['id']}: la publicación se cortó y no se sabe si salió.", file=sys.stderr)
    return 1 if pendientes else 0


def _instagram():
    from publicador.instagram import Instagram

    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        raise SystemExit("Falta IG_ACCESS_TOKEN en .env.")
    return Instagram(token)


def cmd_medir(args):
    from agente import analista

    db = _base(args)
    ig = _instagram()
    hechos = analista.medir(db, ig, _nombre(args))
    for post_id, horas in hechos:
        print(f"Post {post_id}: métricas a las {horas} h guardadas.")
    cuenta = analista.foto_de_cuenta(db, ig, _nombre(args))
    print(f"{len(hechos)} mediciones nuevas. Seguidores: {cuenta.get('followers_count')}.")
    return 0


def cmd_aprender(args):
    from agente import analista

    db = _base(args)
    aprendizajes, decisiones, nuevas = analista.aprender(_claude(db), db, cargar_nicho(args.nicho), _nombre(args))
    if not aprendizajes and not nuevas:
        print("Todavía no hay posts medidos a las 72 h.")
        return 0
    print("Aprendizajes vigentes:")
    for a in aprendizajes:
        print(f"  - {a}")
    for d in decisiones:
        print(f"Hipótesis {d.id}: {d.estado}. {d.evidencia}")
    for n in nuevas:
        print(f"Hipótesis nueva ({n.variable}): {n.enunciado}")
    return 0


def cmd_resultados(args):
    from agente import analista

    db = _base(args)
    nombre = _nombre(args)
    posts = db.publicados_con_metricas(nombre, analista.HORAS_SCORE)
    if not posts:
        print("Todavía no hay posts medidos a las 72 h.")
        return 0
    for p in posts[-15:]:
        m = p["metricas"]
        print(f"{p['id']:>4}  score {m.get('score') or 0:.4f}  alcance {m.get('reach', 0):>6}  "
              f"guardados {m.get('saved', 0):>4}  compartidos {m.get('shares', 0):>4}  {p['tema']}")
    tabla, mediana = analista.estadisticas(db, nombre)
    print(f"\nMediana del score a 72 h: {mediana:.4f}")
    for dimension, filas in tabla.items():
        print(f"{dimension}: " + ", ".join(f"{k} {e}/{e + f}" for k, (e, f) in filas.items()))
    for a in db.aprendizajes(nombre):
        print(f"- {a}")
    return 0


def cmd_alertas(args):
    from agente import alertas

    db = _base(args)
    presupuesto = int(os.environ.get("PRESUPUESTO_TOKENS_DIA", PRESUPUESTO_POR_DEFECTO))
    ig = _instagram() if os.environ.get("IG_ACCESS_TOKEN") else None
    todas = alertas.revisar(db, _nombre(args), presupuesto, ig)
    nuevas = todas if args.todas else alertas.pendientes_de_enviar(db, todas)
    if not nuevas:
        print("Sin alertas nuevas.")
        return 0
    texto = alertas.formatear(nuevas, cargar_nicho(args.nicho).get("slug", _nombre(args)))
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        alertas.Telegram(token, chat).enviar(texto)
        print(f"Enviadas {len(nuevas)} alertas por Telegram.")
    else:
        print(texto)
    alertas.marcar_enviadas(db, nuevas)
    return 1 if any(a.nivel == "urgente" for a in nuevas) else 0


def cmd_probar_r2(args):
    """Sube la imagen de prueba y comprueba que la URL sea pública y válida para Instagram. No publica nada."""
    from agente.almacenamiento import R2
    from publicador.instagram import validar_imagen

    url = R2().subir(RAIZ / "assets" / "prueba.jpg", "pruebas/prueba.jpg")
    validar_imagen(url)
    print(f"R2 funciona. Imagen pública en: {url}")
    return 0


def cmd_pausa(args):
    _base(args).pausar(True)
    print("Publicación en pausa. Nada se publica hasta «reanudar».")
    return 0


def cmd_reanudar(args):
    _base(args).pausar(False)
    print("Publicación reanudada.")
    return 0


def cmd_estado(args):
    db = _base(args)
    nombre = _nombre(args)
    print(f"Publicación: {'EN PAUSA' if db.pausado() else 'activa'}")
    if db.ajuste("score_en_caida") == "1":
        print("Atención: el score bajó dos semanas seguidas (ver «resultados»).")
    print(f"Tokens usados hoy: {db.tokens_hoy():,}")
    print(f"Publicados hoy: {db.publicados_hoy(nombre)}")
    for estado in ("idea", "revisado", "aprobado", "publicado", "descartado", "error", "revisar_manual"):
        print(f"  {estado}: {len(db.posts(nombre, [estado], limite=10_000))}")
    publicados = db.posts(nombre, ["publicado"], limite=10_000)
    if publicados:
        sin_editar = sum(1 for p in publicados if not p["editado"])
        print(f"Publicados sin editar: {sin_editar}/{len(publicados)} ({sin_editar * 100 // len(publicados)}%)")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="agente", description="Pipeline diario de contenido para Instagram.")
    parser.add_argument("--nicho", type=Path, default=RAIZ / "nichos" / "peludos-es.yaml")
    parser.add_argument("--db", type=Path, default=RAIZ / "datos" / "agente.db")
    parser.add_argument("--salida", type=Path, default=RAIZ / "salida")
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("diario", help="investiga, planea, crea y revisa; deja posts en la cola")
    p.add_argument("--cantidad", type=int, help="posts a preparar (por defecto, la frecuencia del nicho)")
    p.set_defaults(func=cmd_diario)
    sub.add_parser("investigar", help="solo corre el Investigador y muestra las señales").set_defaults(func=cmd_investigar)
    sub.add_parser("cola", help="lista los posts esperando aprobación").set_defaults(func=cmd_cola)
    p = sub.add_parser("ver", help="muestra el guion y la revisión de un post")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_ver)
    p = sub.add_parser("aprobar", help="aprueba un post para publicarlo")
    p.add_argument("id", type=int)
    p.add_argument("--para", type=_fecha, help="fecha y hora local, \"AAAA-MM-DD HH:MM\"")
    p.set_defaults(func=cmd_aprobar)
    p = sub.add_parser("rechazar", help="descarta un post y guarda el motivo")
    p.add_argument("id", type=int)
    p.add_argument("--motivo", required=True)
    p.set_defaults(func=cmd_rechazar)
    p = sub.add_parser("rehacer", help="vuelve a renderizar un post después de editar su guion.json")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_rehacer)
    sub.add_parser("publicar", help="publica los aprobados cuya hora llegó").set_defaults(func=cmd_publicar)
    sub.add_parser("medir", help="guarda las métricas de los posts a las 24, 72 y 168 h y los seguidores").set_defaults(func=cmd_medir)
    sub.add_parser("aprender", help="el Analista resume qué funciona y actualiza las hipótesis (semanal)").set_defaults(func=cmd_aprender)
    sub.add_parser("resultados", help="score de los últimos posts, bandit y aprendizajes").set_defaults(func=cmd_resultados)
    p = sub.add_parser("alertas", help="revisa la salud del agente y avisa por Telegram (o en pantalla)")
    p.add_argument("--todas", action="store_true", help="muestra también las alertas ya enviadas hoy")
    p.set_defaults(func=cmd_alertas)
    sub.add_parser("probar-r2", help="sube una imagen de prueba a R2 y verifica la URL pública").set_defaults(func=cmd_probar_r2)
    sub.add_parser("pausa", help="interruptor de emergencia: detiene toda publicación").set_defaults(func=cmd_pausa)
    sub.add_parser("reanudar", help="vuelve a permitir publicar").set_defaults(func=cmd_reanudar)
    sub.add_parser("estado", help="resumen de la cola, tokens y pausa").set_defaults(func=cmd_estado)

    args = parser.parse_args(argv)
    load_dotenv(RAIZ / ".env")
    from agente.almacenamiento import AlmacenamientoError
    from agente.pipeline import ColaError
    from agente.alertas import TelegramError
    from publicador.instagram import InstagramError

    try:
        return args.func(args)
    except (ColaError, AlmacenamientoError, InstagramError, TelegramError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
