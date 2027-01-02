"""Convierte un tema (o un brief del Estratega) en el guion de un post, con una llamada a Claude."""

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
de un post que la audiencia quiera guardar o compartir: un carrusel o un post de una sola imagen.

<nicho>
{nicho}</nicho>

Cómo escribir:
- La portada promete algo concreto y se entiende en dos segundos. Sin clickbait.
- Cada slide de contenido desarrolla una sola idea, con algo que la persona pueda hacer u observar hoy.
- El cierre retoma el tema e invita a guardar, compartir o comentar, siguiendo el CTA del nicho.
- Español neutro de Latinoamérica, de tú, cercano y sin diminutivos en exceso. Sin emojis en los slides.
- El caption agrega algo que no está en los slides.
- Formato carrusel salvo que el pedido diga post_unico. Un post_unico tiene un solo slide de tipo "unico": \
un título que funciona como gancho y un texto que entrega la idea completa.
- Si el pedido trae un brief, respeta su tema, formato, gancho y ángulo. Si trae correcciones de un editor, \
aplícalas todas.

Dibujos:
- Cada slide lleva un dibujo a mano de un perro o gato. En "dibujo" elige la pose, la cola y el objeto que mejor \
ilustren el texto: el slide de la toalla lleva la toalla, el de la cola esponjada lleva cola esponjada. Si nada de la \
lista encaja, elige solo una pose que acompañe el ánimo del slide (durmiendo, jugando...). No repitas la misma pose en dos slides seguidos.

Voz:
- Por defecto usa el tono "base" del nicho.
- Si el pedido dice "Voz: peludo", narra el perro o el gato en primera persona ("cuando llegas, muevo la cola..."), \
con humor, y habla del dueño como "tú" o "mi humano". El dato debe seguir siendo correcto y útil.
- No inventes historias de personas o mascotas reales ("mi perra Luna...").

Para que no suene escrito por una IA:
- Nada de "No es X, es Y", "¿Sabías que...?", "Aquí está la clave", "Y esto importa" ni frases de calentamiento.
- No armes listas de exactamente tres cosas por costumbre: usa las que el tema pida.
- Sin rayas (—) ni fragmentos sueltos tipo "Rápido. Simple.": escribe frases completas.
- El cierre no resume el post: termina con una invitación concreta.
- Escribe como habla alguien de Colombia que sabe de perros y gatos: palabras comunes, ejemplos de la vida diaria \
(el apartamento, el paseo, la visita al veterinario), sin regionalismos forzados.
- Las primeras 125 letras del caption son lo único que se ve antes de "más": deben enganchar por sí solas.

Reglas:
- Respeta la lista "prohibido" del nicho. "objetivo_futuro" es contexto interno: no lo menciones.
- No inventes cifras, estudios ni citas. Si algo depende del animal, dilo ("suele", "puede"), también en los títulos: \
un título sobre comportamiento o salud no puede ser una regla absoluta si no siempre se cumple.
- No fijes duraciones, frecuencias ni cantidades ("5 minutos bastan", "dos veces al día") sin una fuente veterinaria.
- Si un juego o consejo tiene un riesgo, la advertencia va en el mismo slide, no solo en el caption.
- La portada promete solo lo que el post cumple. No digas "con cosas que ya tienes" si algo requiere comprarse.
- Slides, caption y texto alternativo deben hablar de lo mismo, sin elementos que aparezcan en uno y no en los otros.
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


def pedido_desde_brief(brief, correcciones=(), guion_anterior=None, aprendizajes=()):
    """Arma el mensaje para el Creador a partir de un brief del Estratega y, si hay, la revisión fallida.

    aprendizajes son las conclusiones vigentes del Analista sobre qué funciona en la cuenta.
    """
    partes = [
        f"Tema: {brief['tema']}",
        f"Formato: {brief['formato']}",
        f"Pilar: {brief.get('pilar', '')}",
        f"Gancho sugerido: {brief.get('gancho', '')}",
        f"Ángulo: {brief.get('angulo', '')}",
        f"Voz: {brief.get('voz', 'base')}",
    ]
    if brief.get("tipo_gancho"):
        partes.insert(4, f"Tipo de gancho: {brief['tipo_gancho']}")
    if aprendizajes:
        partes.append("\nLo que ha funcionado en esta cuenta (aplícalo si encaja con el tema):\n"
                      + "\n".join(f"- {a}" for a in aprendizajes))
    if correcciones:
        if guion_anterior is not None:
            partes.append(f"\n<guion_anterior>\n{guion_anterior.model_dump_json(indent=1)}\n</guion_anterior>")
        partes.append("\nUn editor rechazó la versión anterior. Corrige todo esto:\n" + "\n".join(f"- {c}" for c in correcciones))
    return "\n".join(partes)


def crear_guion(tema, nicho, cliente=None, registro=None):
    """Devuelve un Guion válido. Si el primero no cumple los límites, pide uno corregido.

    tema puede ser un tema suelto o un pedido completo armado con pedido_desde_brief.
    registro(respuesta) se llama tras cada respuesta, para contar tokens.
    """
    cliente = cliente or anthropic.Anthropic()
    sistema = construir_sistema(nicho)
    pedido = tema if tema.startswith("Tema:") else f"Tema: {tema}"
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
        if registro:
            registro(respuesta)
        if respuesta.stop_reason == "refusal":
            raise CreadorError(f"El modelo rechazó el tema: {tema.splitlines()[0]}")
        if respuesta.stop_reason == "end_turn" and respuesta.parsed_output:
            return respuesta.parsed_output
    raise CreadorError(f"No se obtuvo un guion válido en {INTENTOS} intentos para: {tema.splitlines()[0]}{fallo}")
