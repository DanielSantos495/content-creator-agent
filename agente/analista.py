"""Analista y motor de decisión (Fase 4).

- medir: guarda las métricas de cada post publicado a las 24, 72 y 168 horas, y una foto diaria de la cuenta.
- elegir_brazos: Thompson sampling sobre el pilar y, por separado, sobre el tipo de gancho. Con un post al día,
  25 combinaciones tardarían meses en probarse; dos bandits de 5 brazos aprenden con cada post.
  El bandit decide qué probar; el Estratega elige el tema concreto con las señales del día.
- aprender: una vez por semana, Claude resume qué funciona (aprendizajes), decide sobre las hipótesis
  abiertas y propone hasta dos nuevas. Las reglas duras (mínimo de posts, límites) las aplica el código.
"""

import json
import random
import statistics
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from agente.db import ahora
from agente.llm import formato_json, json_final, nicho_texto

PUNTOS_DE_MEDICION = (24, 72, 168)
HORAS_SCORE = 72  # el score se compara siempre a la misma edad del post
TIPOS_GANCHO = ["pregunta", "lista", "dato_curioso", "error_comun", "como_saber"]
EXPLORACION = 0.2  # mínimo de exploración para no encasillarse
MIN_POSTS_HIPOTESIS = 6  # menos posts que esto no alcanza para confirmar ni descartar
MAX_APRENDIZAJES = 20
MAX_HIPOTESIS_NUEVAS = 2
VARIABLES = ["pilar", "formato", "voz", "tipo_gancho", "hora", "dia"]


def score(metricas):
    """(guardados + 2 x compartidos) / alcance. None si todavía no hay alcance."""
    alcance = metricas.get("reach") or 0
    if not alcance:
        return None
    return round((metricas.get("saved", 0) + 2 * metricas.get("shares", 0)) / alcance, 5)


def _ventana(horas):
    """Una medición vale para un punto si se toma antes de 1,5 veces esas horas; si no, se salta."""
    return horas * 1.5


def medir(db, instagram, nombre, momento=None):
    """Mide los posts que llegaron a un punto de medición. Devuelve [(post_id, horas)] de lo guardado."""
    momento = momento or ahora()
    hechos = []
    for post in db.posts(nombre, ["publicado"], limite=10_000):
        if not post["ig_media_id"] or not post["publicado"]:
            continue
        edad = (momento - datetime.fromisoformat(post["publicado"])).total_seconds() / 3600
        medidas = db.horas_medidas(post["id"])
        pendientes = [h for h in PUNTOS_DE_MEDICION if h <= edad < _ventana(h) and h not in medidas]
        if not pendientes:
            continue
        datos = instagram.metricas(post["ig_media_id"])
        if not datos:
            continue  # Instagram puede tardar hasta 48 horas en tener datos: se intenta en la próxima corrida
        datos = {**datos, "score": score(datos), "edad_horas": round(edad, 1)}
        horas = max(pendientes)  # una sola foto por corrida, en el punto más reciente alcanzado
        db.guardar_metrica(post["id"], horas, datos)
        hechos.append((post["id"], horas))
    return hechos


def foto_de_cuenta(db, instagram, nombre, fecha=None):
    cuenta = instagram.cuenta()
    datos = instagram.resumen_cuenta(cuenta["id"])
    fecha = fecha or datetime.now().astimezone().date().isoformat()
    db.guardar_cuenta(nombre, fecha, datos.get("followers_count"), datos.get("media_count"), datos)
    return datos


# Motor de decisión

def brazo(post):
    brief = post["brief"] if isinstance(post["brief"], dict) else json.loads(post["brief"])
    return (brief.get("pilar"), brief.get("tipo_gancho"))


def estadisticas(db, nombre):
    """Éxitos y fracasos por pilar y por tipo de gancho.

    Éxito = score a las 72 h por encima de la mediana de la cuenta. Devuelve ({"pilar": {...}, "tipo_gancho": {...}}, mediana).
    """
    posts = [p for p in db.publicados_con_metricas(nombre, HORAS_SCORE) if p["metricas"].get("score") is not None]
    tabla = {"pilar": {}, "tipo_gancho": {}}
    if not posts:
        return tabla, None
    mediana = statistics.median(p["metricas"]["score"] for p in posts)
    for p in posts:
        exito = p["metricas"]["score"] > mediana
        for dimension, valor in zip(("pilar", "tipo_gancho"), brazo(p)):
            e, f = tabla[dimension].get(valor, (0, 0))
            tabla[dimension][valor] = (e + exito, f + (not exito))
    return tabla, mediana


def _elegir(opciones, tabla, rng):
    """Un valor por Thompson sampling, con EXPLORACION de probabilidad de probar el menos usado."""
    if rng.random() < EXPLORACION:
        menos = min(sum(tabla.get(o, (0, 0))) for o in opciones)
        return rng.choice([o for o in opciones if sum(tabla.get(o, (0, 0))) == menos]), "exploración"
    muestras = {o: rng.betavariate(tabla.get(o, (0, 0))[0] + 1, tabla.get(o, (0, 0))[1] + 1) for o in opciones}
    elegido = max(muestras, key=muestras.get)
    e, f = tabla.get(elegido, (0, 0))
    return elegido, (f"{e} de {e + f} sobre la mediana" if e + f else "sin datos")


def elegir_brazos(db, nicho, nombre, cantidad, rng=None):
    """Devuelve `cantidad` combinaciones distintas [{"pilar", "tipo_gancho", "motivo"}]."""
    rng = rng or random.Random()
    tabla, _ = estadisticas(db, nombre)
    elegidos = []
    for _ in range(cantidad):
        for _intento in range(20):  # evita repetir la misma combinación en un plan
            pilar, m1 = _elegir(nicho["pilares"], tabla["pilar"], rng)
            tipo, m2 = _elegir(TIPOS_GANCHO, tabla["tipo_gancho"], rng)
            if (pilar, tipo) not in [(e["pilar"], e["tipo_gancho"]) for e in elegidos]:
                break
        elegidos.append({"pilar": pilar, "tipo_gancho": tipo, "motivo": f"pilar: {m1}; gancho: {m2}"})
    return elegidos


# Resumen para el Analista (lo calcula el código para que el modelo no invente números)

def _local(texto):
    return datetime.fromisoformat(texto).astimezone()


def resumen(db, nombre, dias=60):
    desde = ahora() - timedelta(days=dias)
    posts = [
        p for p in db.publicados_con_metricas(nombre, HORAS_SCORE)
        if p["metricas"].get("score") is not None and datetime.fromisoformat(p["publicado"]) >= desde
    ]
    if not posts:
        return {"posts_medidos": 0}
    mediana = statistics.median(p["metricas"]["score"] for p in posts)

    def valor(p, variable):
        if variable == "hora":
            return f"{_local(p['publicado']).hour:02d}h"
        if variable == "dia":
            return ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"][_local(p["publicado"]).weekday()]
        return p["brief"].get(variable) or p.get(variable)

    por_variable = {}
    for variable in VARIABLES:
        grupos = {}
        for p in posts:
            grupos.setdefault(str(valor(p, variable)), []).append(p["metricas"]["score"])
        por_variable[variable] = {
            k: {"n": len(v), "score_medio": round(statistics.mean(v), 5), "sobre_mediana": sum(x > mediana for x in v)}
            for k, v in sorted(grupos.items())
        }
    ordenados = sorted(posts, key=lambda p: p["metricas"]["score"], reverse=True)

    def ficha(p):
        m = p["metricas"]
        return {"id": p["id"], "tema": p["tema"], "gancho": p["gancho"], "formato": p["formato"], "pilar": p["pilar"],
                "voz": p["brief"].get("voz"), "tipo_gancho": p["brief"].get("tipo_gancho"), "score": m["score"],
                "alcance": m.get("reach"), "guardados": m.get("saved"), "compartidos": m.get("shares"),
                "hipotesis_id": p["hipotesis_id"]}

    hipotesis = []
    for h in db.hipotesis(nombre):
        propios = [p["metricas"]["score"] for p in posts if p["hipotesis_id"] == h["id"]]
        hipotesis.append({
            "id": h["id"], "enunciado": h["enunciado"], "variable": h["variable"], "posts_que_la_prueban": len(propios),
            "score_medio_de_esos_posts": round(statistics.mean(propios), 5) if propios else None,
            "sobre_mediana": sum(x > mediana for x in propios),
        })
    return {
        "posts_medidos": len(posts), "mediana_score": mediana, "por_variable": por_variable,
        "mejores": [ficha(p) for p in ordenados[:5]], "peores": [ficha(p) for p in ordenados[-5:]],
        "hipotesis_abiertas": hipotesis,
    }


INSTRUCCIONES = """\
Eres el analista de una cuenta de Instagram. Cada semana miras los resultados y dejas al estratega \
aprendizajes cortos y accionables, y decides qué hipótesis se sostienen.

<nicho>
{nicho}</nicho>

La métrica es score = (guardados + 2 x compartidos) / alcance, medida a las 72 horas. Los números del \
resumen los calculó el código: úsalos tal cual, no inventes otros.

Aprendizajes:
- Entre 3 y {max_aprendizajes} frases cortas (máximo 200 caracteres), cada una con la evidencia entre \
paréntesis: "Los carruseles de juego en casa guardan más que los de curiosidades (score 0,031 vs 0,018; n=6 y 5)".
- Solo afirma lo que tenga al menos 3 posts por grupo. Si hay menos, dilo como señal débil o no lo pongas.
- Mantén los aprendizajes anteriores que los datos nuevos no contradicen; quita o corrige los que sí.
- Accionables para quien elige temas y escribe: qué hacer más, qué hacer menos.

Hipótesis:
- Para cada hipótesis abierta decide: "confirmada", "descartada" o "abierta". Solo puedes confirmar o \
descartar si tiene al menos {min_hipotesis} posts que la prueban; si no, déjala abierta.
- Propón como máximo {max_nuevas} hipótesis nuevas que se puedan probar con los próximos posts, sobre una \
de estas variables: {variables}. Formúlalas como comparación ("los posts de X superan a los de Y").
- Si hay muy pocos datos, está bien no proponer nada."""


class DecisionHipotesis(BaseModel):
    id: int
    estado: Literal["abierta", "confirmada", "descartada"]
    evidencia: str = Field(description="Números del resumen que justifican la decisión")


class NuevaHipotesis(BaseModel):
    enunciado: str
    variable: Literal["pilar", "formato", "voz", "tipo_gancho", "hora", "dia", "tema"]


class Analisis(BaseModel):
    aprendizajes: list[str]
    hipotesis: list[DecisionHipotesis]
    nuevas: list[NuevaHipotesis]


def sistema(nicho):
    return INSTRUCCIONES.format(
        nicho=nicho_texto(nicho), max_aprendizajes=MAX_APRENDIZAJES, min_hipotesis=MIN_POSTS_HIPOTESIS,
        max_nuevas=MAX_HIPOTESIS_NUEVAS, variables=", ".join(NuevaHipotesis.model_fields["variable"].annotation.__args__),
    )


def pedido(datos, aprendizajes):
    return (
        f"<resumen>\n{json.dumps(datos, ensure_ascii=False, indent=1)}\n</resumen>\n\n"
        f"<aprendizajes_anteriores>\n{json.dumps(aprendizajes, ensure_ascii=False, indent=1)}\n</aprendizajes_anteriores>"
    )


def aplicar_reglas(analisis, datos):
    """Lo que el modelo no puede decidir solo: mínimo de posts, límites y hipótesis que no existen."""
    abiertas = {h["id"]: h for h in datos.get("hipotesis_abiertas", [])}
    decisiones = []
    for d in analisis.hipotesis:
        h = abiertas.get(d.id)
        if not h:
            continue
        if d.estado != "abierta" and h["posts_que_la_prueban"] < MIN_POSTS_HIPOTESIS:
            d = d.model_copy(update={"estado": "abierta"})
        decisiones.append(d)
    aprendizajes = [a.strip()[:200] for a in analisis.aprendizajes if a.strip()][:MAX_APRENDIZAJES]
    return aprendizajes, decisiones, analisis.nuevas[:MAX_HIPOTESIS_NUEVAS]


def aprender(claude, db, nicho, nombre):
    """Corre el Analista y guarda el resultado. Devuelve (aprendizajes, decisiones, nuevas)."""
    datos = resumen(db, nombre)
    if not datos["posts_medidos"]:
        return [], [], []
    respuesta = claude.crear(
        "analista",
        max_tokens=8000,
        system=sistema(nicho),
        messages=[{"role": "user", "content": pedido(datos, db.aprendizajes(nombre))}],
        output_config={"format": formato_json(Analisis)},
    )
    aprendizajes, decisiones, nuevas = aplicar_reglas(json_final(respuesta, Analisis), datos)
    if aprendizajes:
        db.reemplazar_aprendizajes(nombre, aprendizajes)
    for d in decisiones:
        if d.estado != "abierta":
            db.actualizar_hipotesis(d.id, d.estado, d.evidencia)
    for n in nuevas:
        db.crear_hipotesis(nombre, n.enunciado, n.variable)
    return aprendizajes, decisiones, nuevas

