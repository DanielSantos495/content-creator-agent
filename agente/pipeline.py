"""Orquestación diaria: Investigador -> Estratega -> Creador -> Revisor -> cola de aprobación -> Publicador."""

import json
from dataclasses import dataclass, field
from pathlib import Path

from creador.diseno import elegir_diseno
from creador.guion import crear_guion, pedido_desde_brief
from creador.modelos import Diseno, Guion
from creador.render import renderizar

from agente import analista, estratega, investigador, revisor
from agente.db import ahora, inicio_del_dia_local, iso
from agente.llm import PresupuestoAgotado

MAX_REESCRITURAS = 2  # veces que el Creador reescribe un post con las correcciones del Revisor
MAX_INTENTOS = 3  # fallos técnicos (red, API) antes de marcar un post como error


@dataclass
class Informe:
    senales_nuevas: int = 0
    en_cola: list = field(default_factory=list)
    descartados: list = field(default_factory=list)
    errores: list = field(default_factory=list)


def posts_por_dia(nicho):
    texto = str(nicho.get("frecuencia", "1"))
    numero = next((int(t) for t in texto.split() if t.isdigit()), 1)
    return max(1, min(numero, 5))


def diario(db, claude, nicho, nombre, salida, cantidad=None, agentes=None):
    """Deja posts nuevos en la cola de aprobación. No publica nada.

    agentes permite reemplazar las funciones de cada agente en las pruebas.
    """
    a = {
        "investigar": investigador.investigar,
        "planear": estratega.planear,
        "crear": lambda pedido: crear_guion(
            pedido, nicho, cliente=claude.cliente, registro=lambda r: claude.registrar("creador", r)
        ),
        "revisar": revisor.revisar,
        "renderizar": renderizar,
        **(agentes or {}),
    }
    informe = Informe()
    cantidad = cantidad or posts_por_dia(nicho)

    if not db.hay_senales_de_hoy(nombre):
        informe.senales_nuevas = db.guardar_senales(nombre, a["investigar"](claude, nicho))

    # Ideas de días anteriores que fallaron por un error técnico se reintentan; no se crean de más.
    viejas = [p for p in db.posts(nombre, ["idea"]) if p["creado"] < inicio_del_dia_local()]
    faltan = cantidad - db.vigentes_de_hoy(nombre) - len(viejas)
    if faltan > 0:
        # Con pocas señales el Estratega puede proponer temas evergreen (lo dice su prompt).
        senales = db.senales_sin_usar(nombre)
        contexto = {
            "brazos": analista.elegir_brazos(db, nicho, nombre, faltan),
            "aprendizajes": db.aprendizajes(nombre),
            "hipotesis": db.hipotesis(nombre),
        }
        for brief in a["planear"](claude, nicho, senales, db.historial(nombre), faltan, contexto):
            db.crear_post(nombre, brief, brief.get("senal_id"))

    for post in db.posts(nombre, ["idea"]):
        try:
            _producir(db, claude, nicho, post, Path(salida), a, informe)
        except PresupuestoAgotado:
            raise
        except Exception as e:  # un post roto no frena a los demás
            intentos = post["intentos"] + 1
            estado = "error" if intentos >= MAX_INTENTOS else "idea"
            db.actualizar(post["id"], intentos=intentos, error=str(e)[:2000], estado=estado)
            informe.errores.append((post["id"], str(e)))
    return informe


def _producir(db, claude, nicho, post, salida, a, informe):
    brief = json.loads(post["brief"])
    aprendizajes = db.aprendizajes(post["nicho"])
    correcciones, guion, revision = [], None, None
    for _ in range(MAX_REESCRITURAS + 1):
        claude.verificar_presupuesto()
        guion = a["crear"](pedido_desde_brief(brief, correcciones, guion, aprendizajes))
        if guion.formato != brief["formato"]:
            correcciones = [f"El formato debe ser {brief['formato']}."]
            continue
        revision = a["revisar"](claude, nicho, guion)
        if revision.aprobado:
            break
        correcciones = revision.motivos()
    else:
        db.actualizar(
            post["id"], estado="descartado", guion=guion.model_dump() if guion else None,
            revision=revision.model_dump() if revision else None,
            motivo_rechazo="Revisor: " + "; ".join(correcciones)[:1000],
        )
        informe.descartados.append(post["id"])
        return

    guion.diseno = Diseno(**elegir_diseno(nicho["estilo_visual"], anterior=db.ultimo_diseno(post["nicho"])))
    carpeta = salida / f"post-{post['id']}"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "guion.json").write_text(guion.model_dump_json(indent=2), encoding="utf-8")
    a["renderizar"](guion, nicho, carpeta)
    db.actualizar(
        post["id"], estado="revisado", guion=guion.model_dump(), revision=revision.model_dump(),
        carpeta=str(carpeta), error=None,
    )
    informe.en_cola.append(post["id"])


# Cola de aprobación

class ColaError(Exception):
    pass


def aprobar(db, post_id, cuando=None):
    post = db.post(post_id)
    if not post or post["estado"] != "revisado":
        raise ColaError(f"El post {post_id} no está esperando aprobación.")
    guardado = Path(post["carpeta"]) / "guion.json"
    if guardado.exists() and json.loads(guardado.read_text(encoding="utf-8")) != json.loads(post["guion"]):
        raise ColaError(f"Editaste el guion.json del post {post_id}. Ejecuta «rehacer {post_id}» antes de aprobarlo.")
    db.actualizar(post_id, estado="aprobado", programado_para=iso(cuando) if cuando else None)


def rechazar(db, post_id, motivo):
    post = db.post(post_id)
    if not post or post["estado"] not in ("revisado", "aprobado"):
        raise ColaError(f"El post {post_id} no está en la cola.")
    db.actualizar(post_id, estado="descartado", motivo_rechazo=f"Daniel: {motivo}")


def rehacer_render(db, nicho, post_id, render=renderizar):
    """Después de editar guion.json a mano: valida, vuelve a renderizar y guarda el guion nuevo."""
    post = db.post(post_id)
    if not post or post["estado"] not in ("revisado", "aprobado"):
        raise ColaError(f"El post {post_id} no está en la cola.")
    carpeta = Path(post["carpeta"])
    guion = Guion.model_validate_json((carpeta / "guion.json").read_text(encoding="utf-8"))
    render(guion, nicho, carpeta)
    db.actualizar(post_id, guion=guion.model_dump(), editado=1)


# Publicación

def caption_final(guion):
    return f"{guion.caption}\n\n{' '.join(guion.hashtags)}"


def publicar(db, nombre, instagram, almacen, max_por_dia):
    """Publica los posts aprobados cuya hora llegó. Devuelve (id, permalink) de cada uno."""
    if db.pausado():
        raise ColaError("La publicación está en pausa. Usa «reanudar» para volver a publicar.")
    hechos = []
    cupo = max_por_dia - db.publicados_hoy(nombre)
    for post in db.listos_para_publicar(nombre)[: max(cupo, 0)]:
        if db.pausado():  # el interruptor se revisa antes de cada post
            break
        guion = Guion.model_validate_json(post["guion"])
        carpeta = Path(post["carpeta"])
        imagenes = sorted(carpeta.glob("slide-*.jpg"), key=lambda p: int(p.stem.split("-")[1]))
        if len(imagenes) != len(guion.slides):
            db.actualizar(post["id"], estado="error", error="Faltan imágenes renderizadas.")
            continue
        try:
            urls = [almacen.subir(img, f"posts/{post['id']}/{img.name}") for img in imagenes]
            cuenta = instagram.cuenta()["id"]
        except Exception as e:  # nada se publicó todavía: se puede reintentar más tarde
            db.actualizar(post["id"], error=str(e)[:2000])
            continue
        db.actualizar(post["id"], estado="publicando")
        try:
            if guion.formato == "post_unico":
                media_id = instagram.publicar_imagen(cuenta, urls[0], caption_final(guion), guion.texto_alternativo)
            else:
                media_id = instagram.publicar_carrusel(cuenta, urls, caption_final(guion))
        except Exception as e:
            # No se sabe si alcanzó a salir: una persona revisa el perfil antes de reintentar.
            db.actualizar(post["id"], estado="revisar_manual", error=str(e)[:2000])
            continue
        try:
            enlace = instagram.permalink(media_id)
        except Exception:
            enlace = None
        db.actualizar(post["id"], estado="publicado", ig_media_id=media_id, permalink=enlace, publicado=iso(ahora()))
        hechos.append((post["id"], enlace))
    return hechos
