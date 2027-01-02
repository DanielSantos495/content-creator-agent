"""Alertas y guardrails, sin red."""

from datetime import timedelta

import pytest

from agente import alertas
from agente.db import Base, ahora, iso
from tests.test_agente import brief


@pytest.fixture
def db():
    return Base(":memory:")


def post(db, estado, **campos):
    pid = db.crear_post("p", brief())
    db.actualizar(pid, estado=estado, **campos)
    return pid


def claves(lista):
    return {a.clave for a in lista}


def test_cola_errores_y_pausa(db):
    post(db, "revisado")
    m = post(db, "revisar_manual")
    e = post(db, "error", error="timeout")
    db.pausar(True)
    r = alertas.revisar(db, "p", 1000)
    assert {"pausa", f"manual-{m}", f"error-{e}", "cola-1"} <= claves(r)
    assert next(a for a in r if a.clave == "cola-1").nivel == "aviso"  # recién llegado


def test_cola_vieja_es_urgente(db):
    pid = post(db, "revisado")
    db.con.execute("UPDATE posts SET actualizado = ? WHERE id = ?", (iso(ahora() - timedelta(hours=30)), pid))
    assert next(a for a in alertas.revisar(db, "p", 1000) if a.clave == "cola-1").nivel == "urgente"


def test_sin_posts_y_presupuesto(db):
    db.registrar_uso("creador", 850, 0)
    assert {"sin-posts", "presupuesto"} <= claves(alertas.revisar(db, "p", 1000))


def test_token_de_instagram(db):
    class Roto:
        def cuenta(self):
            raise RuntimeError("token vencido")

    assert "token" in claves(alertas.revisar(db, "p", 10**9, Roto()))


def publicado_con_score(db, dias, score):
    pid = post(db, "publicado", publicado=iso(ahora() - timedelta(days=dias)), ig_media_id="m")
    db.guardar_metrica(pid, 72, {"reach": 100, "score": score})


def test_score_en_caida_dos_semanas(db):
    for dias, score in [(18, 0.06), (16, 0.05), (11, 0.04), (9, 0.04), (4, 0.02), (2, 0.03)]:
        publicado_con_score(db, dias, score)
    r = alertas.revisar(db, "p", 10**9)
    assert "score" in claves(r) and db.ajuste("score_en_caida") == "1"


def test_score_que_sube_no_alerta(db):
    for dias, score in [(18, 0.02), (11, 0.03), (4, 0.05)]:
        publicado_con_score(db, dias, score)
    assert "score" not in claves(alertas.revisar(db, "p", 10**9)) and db.ajuste("score_en_caida") == "0"


def test_no_repite_el_mismo_aviso_en_el_dia(db):
    post(db, "revisado")
    r = alertas.revisar(db, "p", 10**9)
    assert alertas.pendientes_de_enviar(db, r)
    alertas.marcar_enviadas(db, r)
    assert alertas.pendientes_de_enviar(db, alertas.revisar(db, "p", 10**9)) == []
    post(db, "revisado")  # cambia la cola: aviso nuevo
    assert claves(alertas.pendientes_de_enviar(db, alertas.revisar(db, "p", 10**9))) == {"cola-2"}


def test_formatear_pone_primero_lo_urgente():
    texto = alertas.formatear([alertas.Alerta("a", "aviso", "uno"), alertas.Alerta("b", "urgente", "dos")])
    assert texto.index("dos") < texto.index("uno")


def test_telegram_no_filtra_el_token(monkeypatch):
    import requests

    def falla(*a, **k):
        raise requests.ConnectionError("https://api.telegram.org/botSECRETO/sendMessage")

    monkeypatch.setattr(requests, "post", falla)
    with pytest.raises(alertas.TelegramError) as e:
        alertas.Telegram("SECRETO", "1").enviar("hola")
    assert "SECRETO" not in str(e.value)
