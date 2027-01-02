"""Alertas y guardrails (Fase 5): revisa la salud del agente y avisa por Telegram.

No publica ni cambia posts. Lo único que puede hacer por su cuenta es dejar marcado en la base que el score
cayó dos semanas seguidas (ajuste "score_en_caida"), para que una futura publicación automática vuelva a
pedir aprobación humana.
"""

import statistics
from dataclasses import dataclass
from datetime import timedelta

import requests

from agente.analista import HORAS_SCORE
from agente.db import ahora, inicio_del_dia_local, iso

UMBRAL_PRESUPUESTO = 0.8  # avisa al pasar el 80% de los tokens del día
HORAS_COLA = 20  # un post revisado que espera más que esto merece un recordatorio


@dataclass
class Alerta:
    clave: str  # identifica el aviso para no repetirlo el mismo día
    nivel: str  # "urgente" o "aviso"
    texto: str


def _medianas_semanales(db, nombre, semanas=3):
    """Mediana del score a 72 h de los posts publicados en cada una de las últimas semanas (la más reciente primero)."""
    posts = [p for p in db.publicados_con_metricas(nombre, HORAS_SCORE) if p["metricas"].get("score") is not None]
    fin = ahora()
    medianas = []
    for _ in range(semanas):
        inicio = fin - timedelta(days=7)
        scores = [p["metricas"]["score"] for p in posts if iso(inicio) <= p["publicado"] < iso(fin)]
        medianas.append(statistics.median(scores) if scores else None)
        fin = inicio
    return medianas


def score_en_caida(db, nombre):
    """True si la mediana semanal bajó dos semanas seguidas (la semana pasada < la anterior < la de antes)."""
    m = _medianas_semanales(db, nombre)
    return None not in m and m[0] < m[1] < m[2]


def revisar(db, nombre, presupuesto, instagram=None):
    """Devuelve las alertas de este momento. instagram (opcional) permite comprobar que el token sigue sirviendo."""
    alertas = []
    if db.pausado():
        alertas.append(Alerta("pausa", "aviso", "La publicación está en pausa. Usa «reanudar» cuando quieras volver a publicar."))

    for p in db.posts(nombre, ["revisar_manual"]):
        alertas.append(Alerta(f"manual-{p['id']}", "urgente",
                              f"La publicación del post {p['id']} se cortó y no se sabe si salió. Revisa el perfil antes de reintentar."))
    for p in db.posts(nombre, ["error"]):
        alertas.append(Alerta(f"error-{p['id']}", "urgente",
                              f"El post {p['id']} falló varias veces: {(p['error'] or '')[:200]}"))

    limite = iso(ahora() - timedelta(hours=HORAS_COLA))
    en_cola = db.posts(nombre, ["revisado"])
    viejos = [p for p in en_cola if p["actualizado"] < limite]
    if en_cola:
        temas = "; ".join(f"{p['id']}: {p['tema']}" for p in en_cola[:5])
        nivel = "urgente" if viejos else "aviso"
        alertas.append(Alerta(f"cola-{len(en_cola)}", nivel, f"{len(en_cola)} post(s) esperan tu aprobación ({temas})."))

    aprobados = db.posts(nombre, ["aprobado"])
    publicados_hoy = db.publicados_hoy(nombre)
    if not aprobados and not en_cola and not publicados_hoy:
        alertas.append(Alerta("sin-posts", "aviso", "No hay nada aprobado ni en cola para publicar hoy."))

    usados = db.tokens_hoy()
    if usados >= presupuesto * UMBRAL_PRESUPUESTO:
        alertas.append(Alerta("presupuesto", "aviso",
                              f"Van {usados:,} tokens hoy, el {usados * 100 // presupuesto}% del presupuesto diario."))

    if instagram is not None:
        try:
            instagram.cuenta()
        except Exception as e:  # token vencido, permiso quitado o caída de la API
            alertas.append(Alerta("token", "urgente", f"Instagram no respondió con el token actual: {str(e)[:200]}"))

    caida = score_en_caida(db, nombre)
    db.guardar_ajuste("score_en_caida", "1" if caida else "0")
    if caida:
        m = _medianas_semanales(db, nombre)
        alertas.append(Alerta("score", "urgente",
                              "El score bajó dos semanas seguidas (mediana "
                              f"{m[2]:.4f} → {m[1]:.4f} → {m[0]:.4f}). Revisa los aprendizajes y los temas recientes."))
    return alertas


def pendientes_de_enviar(db, alertas):
    """Quita las alertas que ya se enviaron hoy, para no repetir el mismo aviso en cada corrida."""
    hoy = inicio_del_dia_local()[:10]
    nuevas = []
    for a in alertas:
        clave = f"alerta:{a.clave}"
        if db.ajuste(clave) != hoy:
            nuevas.append(a)
    return nuevas


def marcar_enviadas(db, alertas):
    hoy = inicio_del_dia_local()[:10]
    for a in alertas:
        db.guardar_ajuste(f"alerta:{a.clave}", hoy)


def formatear(alertas, cuenta="peludos"):
    urgentes = [a for a in alertas if a.nivel == "urgente"]
    avisos = [a for a in alertas if a.nivel != "urgente"]
    lineas = [f"Agente de {cuenta}"]
    lineas += [f"🔴 {a.texto}" for a in urgentes]
    lineas += [f"• {a.texto}" for a in avisos]
    return "\n".join(lineas)


class TelegramError(Exception):
    pass


class Telegram:
    """Envía mensajes a un chat con un bot de Telegram (TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID en .env)."""

    def __init__(self, token, chat_id):
        self._token = token
        self.chat_id = chat_id

    def enviar(self, texto):
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{self._token}/sendMessage",
                data={"chat_id": self.chat_id, "text": texto[:4000], "disable_web_page_preview": "true"},
                timeout=30,
            )
        except requests.RequestException as e:
            # El mensaje original incluye la URL con el token: no se propaga.
            raise TelegramError(f"No se pudo conectar con Telegram ({type(e).__name__}).") from None
        if not r.ok:
            raise TelegramError(f"Telegram respondió HTTP {r.status_code}.")
