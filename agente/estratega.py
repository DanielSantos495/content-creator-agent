"""Estratega: elige qué publicar a partir de las señales y de lo ya publicado."""

import json
from typing import Literal

from pydantic import BaseModel, Field

from agente.llm import formato_json, json_final, nicho_texto

INSTRUCCIONES = """\
Eres el estratega de contenido de una cuenta de Instagram. Eliges qué publicar a partir de las señales \
que encontró el investigador y del historial de la cuenta.

<nicho>
{nicho}</nicho>

Criterios:
- Prioriza señales con tracción clara que la audiencia quiera guardar o compartir.
- No repitas un tema del historial ni uno muy parecido. Alterna pilares y formatos.
- Lee los motivos de rechazo del historial: son decisiones del dueño de la cuenta y debes respetarlas.
- Formato "carrusel" para temas con pasos, listas o comparaciones. "post_unico" para una sola idea fuerte, \
un dato curioso o una pregunta. Aproximadamente uno de cada cuatro posts debe ser post_unico.
- Si ninguna señal sirve, puedes proponer un tema evergreen de un pilar poco usado; deja senal_id en null.
- Voz "peludo" (narra el animal en primera persona) en uno de cada cuatro posts, más o menos, sobre todo en \
curiosidades y temas con humor. El resto, voz "base".
- El bloque <ritmo> ya trae contados los formatos, voces y pilares recientes: síguelo.
- El gancho es la frase de portada: concreta, sin clickbait, entendible en dos segundos.
- Si llegan <brazos>, cada post usa el pilar y el tipo de gancho de un brazo distinto, en ese orden: los elige \
un motor estadístico para aprender qué funciona. Tú eliges el mejor tema dentro de ese brazo con las señales; \
si ninguna encaja, propón un tema evergreen de ese pilar.
- Tipos de gancho: pregunta ("¿Tu gato te ignora?"), lista ("4 juegos para..."), dato_curioso ("Amasar es un \
recuerdo de cachorro"), error_comun ("El error al bañar a tu perro"), como_saber ("Cómo saber si tiene frío").
- Lee los <aprendizajes>: son resultados reales de la cuenta. Aplícalos al elegir tema, ángulo y gancho.
- Si una <hipotesis> abierta se puede probar con el brazo, pon su id en hipotesis_id y diseña el post para \
probarla. Si no, deja null."""


class Brief(BaseModel):
    tema: str
    pilar: str = Field(description="Uno de los pilares del nicho, escrito igual")
    formato: Literal["carrusel", "post_unico"]
    gancho: str = Field(description="Frase de portada, máximo 50 caracteres")
    angulo: str = Field(description="Qué hace distinto este post y qué se lleva quien lo lee")
    tipo_gancho: Literal["pregunta", "lista", "dato_curioso", "error_comun", "como_saber"]
    voz: Literal["base", "peludo"] = Field(description="base: tono cercano del nicho. peludo: narra el animal")
    senal_id: int | None = Field(description="ID de la señal en la que se basa, o null")
    hipotesis_id: int | None = Field(description="ID de la hipótesis abierta que prueba este post, o null")
    justificacion: str = Field(description="Por qué este tema hoy, en una frase")


class Plan(BaseModel):
    briefs: list[Brief]


def sistema(nicho):
    return INSTRUCCIONES.format(nicho=nicho_texto(nicho))


def ritmo(historial):
    """Cuenta en código lo que el modelo suele contar mal: formatos y voces recientes.

    historial viene del más nuevo al más viejo; los descartados no salieron, así que no cuentan.
    """
    vivos = [h for h in historial if h.get("estado") != "descartado"]
    carruseles = next((i for i, h in enumerate(vivos) if h["formato"] != "carrusel"), len(vivos))
    sin_peludo = next((i for i, h in enumerate(vivos) if h.get("voz") == "peludo"), len(vivos))
    pilares = {}
    for h in vivos[:8]:
        pilares[h.get("pilar")] = pilares.get(h.get("pilar"), 0) + 1
    lineas = [
        f"- Carruseles seguidos desde el último post_unico: {carruseles}.",
        f"- Posts desde la última voz peludo: {sin_peludo}.",
        f"- Pilares en los últimos 8 posts: {json.dumps(pilares, ensure_ascii=False)}.",
    ]
    if carruseles >= 3:
        lineas.append("- Toca un post_unico en este plan.")
    if sin_peludo >= 3:
        lineas.append("- Toca voz peludo en este plan, si el tema lo permite.")
    return "\n".join(lineas)


def pedido(senales, historial, cantidad, contexto=None):
    resumen_senales = [
        {k: s.get(k) for k in ("id", "tema", "resumen", "evidencia", "traccion", "pilar", "fuente")} for s in senales
    ]
    return (
        f"Elige {cantidad} post(s) para publicar.\n\n"
        f"<senales>\n{json.dumps(resumen_senales, ensure_ascii=False, indent=1)}\n</senales>\n\n"
        f"<historial>\n{json.dumps(historial, ensure_ascii=False, indent=1)}\n</historial>\n\n"
        f"<ritmo>\n{ritmo(historial)}\n</ritmo>"
    ) + bloques_de_aprendizaje(contexto or {})


def bloques_de_aprendizaje(contexto):
    """Lo que viene del Analista: brazos del bandit, aprendizajes e hipótesis abiertas."""
    texto = ""
    if contexto.get("brazos"):
        texto += f"\n\n<brazos>\n{json.dumps(contexto['brazos'], ensure_ascii=False, indent=1)}\n</brazos>"
    if contexto.get("aprendizajes"):
        texto += "\n\n<aprendizajes>\n" + "\n".join(f"- {a}" for a in contexto["aprendizajes"]) + "\n</aprendizajes>"
    if contexto.get("hipotesis"):
        hip = [{k: h[k] for k in ("id", "enunciado", "variable")} for h in contexto["hipotesis"]]
        texto += f"\n\n<hipotesis>\n{json.dumps(hip, ensure_ascii=False, indent=1)}\n</hipotesis>"
    return texto


def filtrar(plan, nicho, senales, cantidad, hipotesis=()):
    """Deja solo briefs con un pilar del nicho; una señal o hipótesis que no existe se cambia por null."""
    ids = {s["id"] for s in senales}
    abiertas = {h["id"] for h in hipotesis}
    briefs = []
    for b in plan.briefs[:cantidad]:
        if b.pilar not in nicho["pilares"]:
            continue
        if b.senal_id not in ids:
            b.senal_id = None
        if b.hipotesis_id not in abiertas:
            b.hipotesis_id = None
        briefs.append(b.model_dump())
    return briefs


def planear(claude, nicho, senales, historial, cantidad=1, contexto=None):
    """contexto (opcional) trae del Analista: brazos, aprendizajes e hipotesis."""
    contexto = contexto or {}
    respuesta = claude.crear(
        "estratega",
        max_tokens=16000,
        system=sistema(nicho),
        messages=[{"role": "user", "content": pedido(senales, historial, cantidad, contexto)}],
        output_config={"format": formato_json(Plan)},
    )
    return filtrar(json_final(respuesta, Plan), nicho, senales, cantidad, contexto.get("hipotesis", ()))
