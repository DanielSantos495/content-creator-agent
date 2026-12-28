"""Convierte un tema en el guion de un carrusel, con una sola llamada a Claude."""

from pathlib import Path

import anthropic
import yaml
from pydantic import ValidationError

from creador.modelos import Guion

MODELO = "claude-opus-5-6"
INTENTOS = 2
EJEMPLOS = Path(__file__).parent / "ejemplos"

INSTRUCCIONES = """\
Eres el creador de contenido de una cuenta de Instagram. A partir de un tema escribes el guion \
de un carrusel que la audiencia quiera guardar o compartir.

<nicho>
{nicho}</nicho>

Cómo escribir:
- La portada promete algo concreto y se entiende en dos segundos. Sin clickbait.
- Cada slide de contenido desarrolla una sola idea, con algo que la persona pueda hacer u observar hoy.
- El cierre retoma el tema e invita a guardar, compartir o comentar, siguiendo el CTA del nicho.
- Español neutro de Latinoamérica, de tú, cercano y sin diminutivos en exceso. Sin emojis en los slides.
- El caption agrega algo que no está en los slides.

Reglas:
- Respeta la lista "prohibido" del nicho. "objetivo_futuro" es contexto interno: no lo menciones.
- No inventes cifras, estudios ni citas. Si algo depende del animal, dilo ("suele", "puede").
- Si el tema toca la salud, recomienda consultar al veterinario en vez de dar un tratamiento.
- Anota en datos_por_verificar toda afirmación de salud, seguridad o comportamiento que hagas.

Estos guiones tienen la calidad esperada. Úsalos como referencia de tono y longitud, no de estructura fija.

{ejemplos}"""


class CreadorError(Exception):
    pass


def cargar_nicho(ruta):
    return yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))


def construir_sistema(nicho):
    ejemplos = "\n\n".join(
        f"<ejemplo>\n{r.read_text(encoding='utf-8').strip()}\n</ejemplo>" for r in sorted(EJEMPLOS.glob("*.json"))
    )
    return INSTRUCCIONES.format(
        nicho=yaml.safe_dump(nicho, allow_unicode=True, sort_keys=False), ejemplos=ejemplos
    )


def crear_guion(tema, nicho, cliente=None):
    """Devuelve un Guion válido. Si el primero no cumple los límites, pide uno corregido."""
    cliente = cliente or anthropic.Anthropic()
    sistema = construir_sistema(nicho)
    pedido = f"Tema: {tema}"
    fallo = ""
    for _ in range(INTENTOS):
        try:
            respuesta = cliente.beta.messages.parse(
                model=MODELO,
                max_tokens=16000,
                # Si el filtro de seguridad rechaza el pedido, la API lo reintenta con otro modelo.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                system=sistema,
                output_config={"effort": "medium"},
                messages=[{"role": "user", "content": pedido + fallo}],
                output_format=Guion,
            )
        except ValidationError as e:
            errores = "\n".join(f"- {'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors())
            fallo = f"\n\nUn intento anterior no cumplió estos límites. Respétalos:\n{errores}"
            continue
        if respuesta.stop_reason == "refusal":
            raise CreadorError(f"El modelo rechazó el tema: {tema}")
        if respuesta.stop_reason == "end_turn" and respuesta.parsed_output:
            return respuesta.parsed_output
    raise CreadorError(f"No se obtuvo un guion válido en {INTENTOS} intentos para: {tema}{fallo}")
