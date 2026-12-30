"""Todo lo que comparten los agentes para hablar con Claude: modelo, presupuesto y el bucle de herramientas."""

import json

import anthropic
import yaml
from anthropic import transform_schema
from pydantic import ValidationError

MODELO = "claude-opus-5-6"
ESFUERZO = "medium"
# Si el filtro de seguridad rechaza un pedido, la API lo reintenta con otro modelo en la misma llamada.
BETAS = ["server-side-fallback-2026-07-01"]


class LLMError(Exception):
    pass


class PresupuestoAgotado(LLMError):
    pass


def nicho_texto(nicho):
    """El nicho en YAML sin la línea gráfica: a los agentes de texto solo les gasta tokens."""
    datos = {k: v for k, v in nicho.items() if k != "estilo_visual"}
    return yaml.safe_dump(datos, allow_unicode=True, sort_keys=False)


def formato_json(modelo):
    return {"type": "json_schema", "schema": transform_schema(modelo)}


class Claude:
    """Envuelve el cliente: aplica el modelo, cuenta tokens por agente y frena al pasar el presupuesto diario."""

    def __init__(self, db, presupuesto_tokens, cliente=None):
        self.db = db
        self.presupuesto = presupuesto_tokens
        self.cliente = cliente or anthropic.Anthropic()

    def crear(self, agente, **parametros):
        self.verificar_presupuesto()
        parametros.setdefault("output_config", {}).setdefault("effort", ESFUERZO)
        respuesta = self.cliente.beta.messages.create(
            model=MODELO, betas=BETAS, fallbacks="default", **parametros
        )
        self.registrar(agente, respuesta)
        return respuesta

    def verificar_presupuesto(self):
        if self.db.tokens_hoy() >= self.presupuesto:
            raise PresupuestoAgotado(
                f"Se alcanzó el presupuesto diario de {self.presupuesto:,} tokens. Sube PRESUPUESTO_TOKENS_DIA o espera a mañana."
            )

    def registrar(self, agente, respuesta):
        uso = respuesta.usage
        servidor = getattr(uso, "server_tool_use", None)
        self.db.registrar_uso(
            agente,
            (uso.input_tokens or 0) + (getattr(uso, "cache_read_input_tokens", 0) or 0)
            + (getattr(uso, "cache_creation_input_tokens", 0) or 0),
            uso.output_tokens or 0,
            (getattr(servidor, "web_search_requests", 0) or 0) if servidor else 0,
        )

    def bucle(self, agente, *, mensajes, herramientas, ejecutar=None, max_pasos=12, **parametros):
        """Bucle de agente escrito a mano: llama, ejecuta las herramientas pedidas y repite.

        Termina cuando Claude responde sin pedir herramientas o al llegar a max_pasos.
        Las herramientas del servidor (búsqueda web) las ejecuta Anthropic; aquí solo se reanudan las pausas.
        """
        mensajes = list(mensajes)
        contenedor = None
        for _ in range(max_pasos):
            if contenedor:
                parametros["container"] = contenedor
            respuesta = self.crear(agente, messages=mensajes, tools=herramientas, **parametros)
            if getattr(respuesta, "container", None):
                contenedor = respuesta.container.id
            if respuesta.stop_reason == "end_turn":
                return respuesta
            if respuesta.stop_reason == "pause_turn":
                mensajes.append({"role": "assistant", "content": respuesta.content})
                continue
            if respuesta.stop_reason != "tool_use":
                raise LLMError(f"{agente} se detuvo antes de terminar ({respuesta.stop_reason}).")
            mensajes.append({"role": "assistant", "content": respuesta.content})
            resultados = []
            for bloque in respuesta.content:
                if bloque.type != "tool_use":
                    continue
                try:
                    contenido, es_error = ejecutar(bloque.name, bloque.input), False
                except Exception as e:  # el error vuelve a Claude para que intente otra cosa
                    contenido, es_error = f"Error: {e}", True
                resultados.append(
                    {"type": "tool_result", "tool_use_id": bloque.id, "content": contenido, "is_error": es_error}
                )
            mensajes.append({"role": "user", "content": resultados})
        raise LLMError(f"{agente} superó el máximo de {max_pasos} pasos sin terminar.")


def json_final(respuesta, modelo):
    """Valida el JSON de la respuesta contra el modelo Pydantic. Está en el último bloque de texto."""
    if respuesta.stop_reason == "refusal":
        raise LLMError("El modelo rechazó el pedido.")
    if respuesta.stop_reason != "end_turn":
        raise LLMError(f"Respuesta sin JSON utilizable ({respuesta.stop_reason}).")
    texto = next((b.text for b in reversed(respuesta.content) if b.type == "text"), "")
    try:
        return modelo.model_validate(json.loads(texto))
    except (ValueError, ValidationError) as e:
        raise LLMError(f"El JSON no cumple el esquema: {e}") from None


def errores_legibles(error):
    return "\n".join(f"- {'.'.join(map(str, x['loc']))}: {x['msg']}" for x in error.errors())
