"""Estratega: elige qué publicar a partir de las señales y de lo ya publicado."""

import json
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from agente.llm import formato_json, json_final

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
curiosidades y temas con humor. Mira el historial para no repetirla seguido. El resto, voz "base".
- El gancho es la frase de portada: concreta, sin clickbait, entendible en dos segundos."""


class Brief(BaseModel):
    tema: str
    pilar: str = Field(description="Uno de los pilares del nicho, escrito igual")
    formato: Literal["carrusel", "post_unico"]
    gancho: str = Field(description="Frase de portada, máximo 50 caracteres")
    angulo: str = Field(description="Qué hace distinto este post y qué se lleva quien lo lee")
    voz: Literal["base", "peludo"] = Field(description="base: tono cercano del nicho. peludo: narra el animal")
    senal_id: int | None = Field(description="ID de la señal en la que se basa, o null")
    justificacion: str = Field(description="Por qué este tema hoy, en una frase")


class Plan(BaseModel):
    briefs: list[Brief]


def planear(claude, nicho, senales, historial, cantidad=1):
    resumen_senales = [
        {k: s[k] for k in ("id", "tema", "resumen", "evidencia", "pilar", "fuente")} for s in senales
    ]
    pedido = (
        f"Elige {cantidad} post(s) para publicar.\n\n"
        f"<senales>\n{json.dumps(resumen_senales, ensure_ascii=False, indent=1)}\n</senales>\n\n"
        f"<historial>\n{json.dumps(historial, ensure_ascii=False, indent=1)}\n</historial>"
    )
    respuesta = claude.crear(
        "estratega",
        max_tokens=16000,
        system=INSTRUCCIONES.format(nicho=yaml.safe_dump(nicho, allow_unicode=True, sort_keys=False)),
        messages=[{"role": "user", "content": pedido}],
        output_config={"format": formato_json(Plan)},
    )
    ids = {s["id"] for s in senales}
    briefs = []
    for b in json_final(respuesta, Plan).briefs[:cantidad]:
        if b.pilar not in nicho["pilares"]:
            continue
        if b.senal_id not in ids:
            b.senal_id = None
        briefs.append(b.model_dump())
    return briefs
