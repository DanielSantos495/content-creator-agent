"""Analista y motor de decisión (Fase 4), sin llamadas reales."""

import json
import random
from datetime import timedelta

import pytest

from agente import analista, estratega
from agente.db import Base, ahora, iso
from creador.guion import cargar_nicho
from tests.test_agente import ClaudeFijo, brief

NICHO = cargar_nicho("nichos/peludos-es.yaml")
JUEGO, CURIO = "juego y enriquecimiento en casa", "curiosidades de perros y gatos"


class InstagramFalso:
    def __init__(self, datos=None):
        self.datos = datos if datos is not None else {"reach": 1000, "saved": 30, "shares": 10, "likes": 80}
        self.pedidos = []

    def metricas(self, media_id):
        self.pedidos.append(media_id)
        return dict(self.datos)

    def cuenta(self):
        return {"id": "17", "username": "peludos"}

    def resumen_cuenta(self, user_id):
        return {"followers_count": 120, "follows_count": 10, "media_count": 9}


@pytest.fixture
def db():
    return Base(":memory:")


def publicado(db, horas_atras, **extra):
    pid = db.crear_post("p", brief(**extra))
    db.actualizar(pid, estado="publicado", ig_media_id=f"m{pid}", publicado=iso(ahora() - timedelta(hours=horas_atras)))
    return pid


def test_score():
    assert analista.score({"reach": 1000, "saved": 30, "shares": 10}) == 0.05
    assert analista.score({"saved": 3}) is None


def test_medir_respeta_los_puntos_y_la_ventana(db):
    a = publicado(db, 10)    # todavía no llega a 24 h
    b = publicado(db, 30)    # 24 h
    c = publicado(db, 80)    # 72 h (la de 24 h ya pasó su ventana: no se etiqueta mal)
    d = publicado(db, 400)   # ya pasó la ventana de 168 h
    ig = InstagramFalso()
    assert sorted(analista.medir(db, ig, "p")) == [(b, 24), (c, 72)]
    assert analista.medir(db, ig, "p") == []  # no repite
    fila = db.publicados_con_metricas("p", 72)[0]
    assert fila["id"] == c and fila["metricas"]["score"] == 0.05 and fila["metricas"]["edad_horas"] >= 80
    assert a not in [p for p, _ in analista.medir(db, ig, "p")] and d


def test_medir_sin_datos_reintenta_despues(db):
    publicado(db, 30)
    assert analista.medir(db, InstagramFalso({}), "p") == []
    assert len(analista.medir(db, InstagramFalso(), "p")) == 1


def test_foto_de_cuenta(db):
    analista.foto_de_cuenta(db, InstagramFalso(), "p", fecha="2026-12-30")
    analista.foto_de_cuenta(db, InstagramFalso(), "p", fecha="2026-12-30")  # mismo día: actualiza
    filas = db.con.execute("SELECT seguidores, publicaciones FROM cuenta").fetchall()
    assert [tuple(f) for f in filas] == [(120, 9)]


def medir_con_score(db, pilar, tipo, score_, hipotesis_id=None):
    pid = publicado(db, 75, pilar=pilar, tipo_gancho=tipo, hipotesis_id=hipotesis_id)
    db.guardar_metrica(pid, 72, {"reach": 1000, "score": score_})
    return pid


def test_bandit_prefiere_lo_que_funciona(db):
    for _ in range(8):
        medir_con_score(db, JUEGO, "lista", 0.08)
        medir_con_score(db, CURIO, "pregunta", 0.01)
    tabla, mediana = analista.estadisticas(db, "p")
    assert tabla["pilar"][JUEGO] == (8, 0) and tabla["tipo_gancho"]["pregunta"] == (0, 8)
    rng = random.Random(1)
    elegidos = [analista.elegir_brazos(db, NICHO, "p", 1, rng)[0] for _ in range(300)]
    juego = sum(e["pilar"] == JUEGO for e in elegidos)
    curio = sum(e["pilar"] == CURIO for e in elegidos)
    assert juego > 150 and curio < 15  # explota lo que funciona
    assert len({e["pilar"] for e in elegidos}) >= 4  # sigue probando los pilares sin datos


def test_brazos_distintos_en_un_plan(db):
    brazos = analista.elegir_brazos(db, NICHO, "p", 3, random.Random(2))
    assert len({(b["pilar"], b["tipo_gancho"]) for b in brazos}) == 3


def test_resumen_y_reglas_de_hipotesis(db):
    hid = db.crear_hipotesis("p", "Los de juego superan a los de curiosidades", "pilar")
    for _ in range(3):
        medir_con_score(db, JUEGO, "lista", 0.05, hipotesis_id=hid)
        medir_con_score(db, CURIO, "pregunta", 0.02)
    datos = analista.resumen(db, "p")
    assert datos["posts_medidos"] == 6
    assert datos["por_variable"]["pilar"][JUEGO]["n"] == 3
    assert datos["hipotesis_abiertas"][0]["posts_que_la_prueban"] == 3
    analisis = analista.Analisis.model_validate({
        "aprendizajes": ["Juego en casa rinde más (0,05 vs 0,02; n=3 y 3)", " "],
        "hipotesis": [{"id": hid, "estado": "confirmada", "evidencia": "x"}, {"id": 999, "estado": "descartada", "evidencia": "y"}],
        "nuevas": [{"enunciado": f"h{i}", "variable": "voz"} for i in range(4)],
    })
    aprendizajes, decisiones, nuevas = analista.aplicar_reglas(analisis, datos)
    assert len(aprendizajes) == 1 and len(nuevas) == 2
    assert [(d.id, d.estado) for d in decisiones] == [(hid, "abierta")]  # 3 posts no alcanzan para confirmar


def test_aprender_guarda_todo(db):
    medir_con_score(db, JUEGO, "lista", 0.05)
    respuesta = {"aprendizajes": ["a1", "a2", "a3"], "hipotesis": [],
                 "nuevas": [{"enunciado": "Los post_unico superan a los carruseles", "variable": "formato"}]}
    db.reemplazar_aprendizajes("p", ["viejo"])
    analista.aprender(ClaudeFijo(respuesta), db, NICHO, "p")
    assert db.aprendizajes("p") == ["a1", "a2", "a3"]
    assert db.hipotesis("p")[0]["variable"] == "formato"


def test_aprender_sin_datos_no_llama(db):
    claude = ClaudeFijo({})
    assert analista.aprender(claude, db, NICHO, "p") == ([], [], [])
    assert claude.pedidos == []


def test_estratega_recibe_brazos_y_aprendizajes():
    texto = estratega.pedido([], [], 1, {"brazos": [{"pilar": JUEGO, "tipo_gancho": "lista", "motivo": "m"}],
                                        "aprendizajes": ["Juego rinde más"], "hipotesis": [
                                            {"id": 3, "enunciado": "e", "variable": "pilar", "estado": "abierta"}]})
    assert "<brazos>" in texto and "- Juego rinde más" in texto and '"id": 3' in texto
    assert "<brazos>" not in estratega.pedido([], [], 1)


def test_crear_post_guarda_hipotesis(db):
    pid = db.crear_post("p", brief(hipotesis_id=4))
    assert db.post(pid)["hipotesis_id"] == 4
    assert json.loads(db.post(pid)["brief"])["tipo_gancho"] == "lista"
