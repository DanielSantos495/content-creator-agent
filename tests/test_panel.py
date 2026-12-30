"""Panel de administración: API sobre una base temporal, sin red."""

import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from agente.db import Base, iso
from creador.guion import EJEMPLOS
from creador.modelos import Guion
from panel import conexiones, demo
from panel.api import Config, crear_app
from panel.datos import normalizar_metricas, tasa_objetivo

NICHO = Path("nichos/peludos-es.yaml")
CARRUSEL = Guion.model_validate_json((EJEMPLOS / "gato-aburrido.json").read_text(encoding="utf-8"))


def render_falso(guion, nicho, carpeta):
    for i in range(len(guion.slides)):
        (carpeta / f"slide-{i + 1}.jpg").write_bytes(b"\xff\xd8\xff")


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    nicho = tmp_path / "peludos-es.yaml"
    shutil.copy(NICHO, nicho)
    db = tmp_path / "agente.db"
    demo.crear(db, nicho, tmp_path / "salida", render=render_falso)
    for var in ("IG_ACCESS_TOKEN", "ANTHROPIC_API_KEY", "PANEL_DEMO"):
        monkeypatch.setenv(var, "")  # así monkeypatch restaura el valor original al terminar
        monkeypatch.delenv(var)
    cliente = TestClient(crear_app(Config(db=db, nicho=nicho, env=tmp_path / ".env")))
    return cliente, db, nicho, tmp_path


def _base(db):
    return Base(db)


def test_resumen_y_listas(entorno):
    c, *_ = entorno
    r = c.get("/api/resumen").json()
    assert r["por_aprobar"] == 2 and r["nicho"] == "peludos-es" and r["demo"] is False
    assert len(c.get("/api/posts?estados=revisado").json()) == 2
    res = c.get("/api/resultados?dias=30").json()
    assert res["medidos"] > 0 and res["tasa_media"] > 0 and len(res["serie"]) == 30
    assert {"pilar", "formato", "voz", "hora", "paleta"} <= set(res["cortes"])
    assert len(res["seguidores"]) > 1
    a = c.get("/api/agente").json()
    assert a["embudo"]["publicados"] <= a["embudo"]["aprobados_por_ti"] <= a["embudo"]["pasaron_revisor"] <= a["embudo"]["ideas"]
    assert set(a["criterios"]) == {"veracidad", "tono", "gancho", "legibilidad", "riesgos"}


def test_aprobar_con_hora_y_reprogramar(entorno):
    c, db, *_ = entorno
    post_id = c.get("/api/posts?estados=revisado").json()[0]["id"]
    cuando = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
    assert c.post(f"/api/posts/{post_id}/aprobar", json={"para": cuando.isoformat()}).status_code == 200
    p = _base(db).post(post_id)
    assert p["estado"] == "aprobado" and p["programado_para"] == iso(cuando)
    # Aprobar dos veces no se puede
    assert c.post(f"/api/posts/{post_id}/aprobar", json={"para": None}).status_code == 409
    assert c.post(f"/api/posts/{post_id}/programar", json={"para": None}).status_code == 200
    assert _base(db).post(post_id)["programado_para"] is None


def test_aprobar_rechaza_horas_pasadas_y_sin_zona(entorno):
    c, *_ = entorno
    post_id = c.get("/api/posts?estados=revisado").json()[0]["id"]
    ayer = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    assert c.post(f"/api/posts/{post_id}/aprobar", json={"para": ayer}).status_code == 422
    assert c.post(f"/api/posts/{post_id}/aprobar", json={"para": "2030-01-01T18:00:00"}).status_code == 422


def test_rechazar_guarda_motivo(entorno):
    c, db, *_ = entorno
    post_id = c.get("/api/posts?estados=revisado").json()[0]["id"]
    assert c.post(f"/api/posts/{post_id}/rechazar", json={"motivo": "muy largo"}).status_code == 200
    p = _base(db).post(post_id)
    assert p["estado"] == "descartado" and p["motivo_rechazo"] == "Daniel: muy largo"


def test_detalle_y_slides(entorno):
    c, *_ = entorno
    post_id = c.get("/api/posts?estados=revisado").json()[0]["id"]
    d = c.get(f"/api/posts/{post_id}").json()
    assert d["guion"]["slides"] and d["revision"]["criterios"]
    assert c.get(f"/api/posts/{post_id}/slides/1").status_code == 200
    assert c.get(f"/api/posts/{post_id}/slides/99").status_code == 404
    assert c.get("/api/posts/99999").status_code == 404


def test_pausa(entorno):
    c, db, *_ = entorno
    assert c.post("/api/pausa", json={"activo": True}).json() == {"pausado": True}
    assert _base(db).pausado()
    c.post("/api/pausa", json={"activo": False})
    assert not _base(db).pausado()


def test_guardar_nicho_conserva_comentarios(entorno):
    c, _, nicho, _ = entorno
    pilares = ["cuidado diario y bienestar", "juego y enriquecimiento en casa"]
    paletas = {"naranja": {"papel": "#fbf5e9", "acento": "#E8743B", "marcador": "#F4B23E"}}
    r = c.put("/api/nicho", json={"pilares": pilares, "estilo_visual": {"paletas": paletas, "papeles": ["liso"]}})
    assert r.status_code == 200
    texto = nicho.read_text(encoding="utf-8")
    assert "# Línea gráfica" in texto  # el comentario sigue ahí
    guardado = yaml.safe_load(texto)
    assert guardado["pilares"] == pilares
    assert guardado["estilo_visual"]["paletas"]["naranja"]["papel"] == "#FBF5E9"
    assert guardado["estilo_visual"]["papeles"] == ["liso"]
    assert guardado["estilo_visual"]["composiciones"] == ["clasica", "invertida", "centro", "nota"]
    assert guardado["tono"] == yaml.safe_load(NICHO.read_text(encoding="utf-8"))["tono"]


@pytest.mark.parametrize("cambio", [
    {"pilares": []},
    {"estilo_visual": {"paletas": {"x": {"papel": "rojo", "acento": "#000000", "marcador": "#000000"}}}},
    {"estilo_visual": {"papeles": ["acuarela"]}},
    {"fuentes": {"rss": ["ftp://algo"]}},
    {"audiencia": "  "},
])
def test_nicho_invalido_no_se_guarda(entorno, cambio):
    c, _, nicho, _ = entorno
    antes = nicho.read_text(encoding="utf-8")
    assert c.put("/api/nicho", json=cambio).status_code == 422
    assert nicho.read_text(encoding="utf-8") == antes


def test_prompts_incluyen_el_nicho(entorno):
    c, *_ = entorno
    prompts = c.get("/api/nicho/prompts").json()
    assert {"investigador", "estratega", "creador", "revisor"} <= {p["agente"] for p in prompts}
    assert all("Entiende y cuida mejor a tu peludo" in p["prompt"] for p in prompts)


def test_claves_en_env(entorno, monkeypatch):
    c, _, _, tmp = entorno
    env = tmp / ".env"
    env.write_text("# comentario\nIG_ACCESS_TOKEN=viejo\nMAX_POSTS_DIA=3\n", encoding="utf-8")
    r = c.post("/api/conexiones/claves", json={"valores": {"IG_ACCESS_TOKEN": "nuevo-token-123456"}})
    assert r.status_code == 200 and r.json()["instagram"]["token"] == "••••3456"
    assert env.read_text(encoding="utf-8") == "# comentario\nIG_ACCESS_TOKEN=nuevo-token-123456\nMAX_POSTS_DIA=3\n"
    assert c.post("/api/conexiones/claves", json={"valores": {"PATH": "/tmp"}}).status_code == 422
    assert c.post("/api/conexiones/claves", json={"valores": {"IG_ACCESS_TOKEN": "a\nB=1"}}).status_code == 422
    assert "nuevo-token" not in json.dumps(c.get("/api/conexiones").json())


def test_normalizar_metricas():
    assert normalizar_metricas('{"reach": 100, "saved": 5, "shares": 3, "score": 0.1}') == {"alcance": 100, "guardados": 5, "compartidos": 3}
    cruda = [{"name": "reach", "values": [{"value": 40}]}, {"name": "saved", "total_value": {"value": 2}}]
    assert normalizar_metricas(cruda) == {"alcance": 40, "guardados": 2}
    assert tasa_objetivo({"alcance": 100, "guardados": 5, "compartidos": 3}) == 0.08
    assert tasa_objetivo({"alcance": 0}) is None


def test_escribir_env_crea_archivo(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    conexiones.escribir_env(tmp_path / ".env", {"ANTHROPIC_API_KEY": "sk-xyz"})
    assert (tmp_path / ".env").read_text() == "ANTHROPIC_API_KEY=sk-xyz\n"


def test_bajo_rendimiento():
    from panel.datos import bajo_rendimiento

    def fila(i, tasa, alcance):
        return {"id": i, "tasa": tasa, "metricas": {"alcance": alcance}}

    filas = [fila(1, .04, 1000), fila(2, .04, 1000), fila(3, .04, 1000), fila(4, .02, 1000), fila(5, .04, 500)]
    r = bajo_rendimiento(filas)
    assert sorted((p["id"], p["motivos"]) for p in r["posts"]) == [(4, ["tasa"]), (5, ["alcance"])]
    assert bajo_rendimiento(filas[:4]) == []  # con menos de 5 medidos no se compara
