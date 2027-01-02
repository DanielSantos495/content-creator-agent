"""Panel en la nube: contraseña, cookie, CSRF, cabeceras, claves de solo lectura y agenda diaria."""

import shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from agente.db import Base
from panel import agenda as agenda_mod
from panel.agenda import Agenda
from panel.api import Config, crear_app

CLAVE = "una-clave-larga-de-prueba"
BOGOTA = ZoneInfo("America/Bogota")


@pytest.fixture
def nube(tmp_path):
    nicho = tmp_path / "peludos-es.yaml"
    shutil.copy(Path("nichos/peludos-es.yaml"), nicho)
    config = Config(db=tmp_path / "agente.db", nicho=nicho, env=tmp_path / ".env", salida=tmp_path / "salida", clave=CLAVE, nube=True)
    return TestClient(crear_app(config), base_url="https://panel.test"), config


def entrar(cliente):
    return cliente.post("/api/sesion", json={"clave": CLAVE})


def test_sin_sesion_la_api_pide_login(nube):
    cliente, _ = nube
    assert cliente.get("/api/resumen").status_code == 401
    assert cliente.get("/api/salud").json() == {"ok": True}
    assert cliente.get("/api/sesion").json() == {"requiere": True, "autenticado": False}


def test_login_y_logout(nube):
    cliente, _ = nube
    r = entrar(cliente)
    assert r.status_code == 200
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
    assert cliente.get("/api/resumen").status_code == 200
    cliente.delete("/api/sesion")
    assert cliente.get("/api/resumen").status_code == 401


def test_cookie_falsa_o_vencida(nube):
    cliente, _ = nube
    cliente.cookies.set("panel_sesion", "9999999999.abc")
    assert cliente.get("/api/resumen").status_code == 401
    cliente.cookies.set("panel_sesion", "1.x")
    assert cliente.get("/api/resumen").status_code == 401


def test_bloquea_tras_varios_fallos(nube):
    cliente, _ = nube
    for _ in range(5):
        assert cliente.post("/api/sesion", json={"clave": "mala"}).status_code == 401
    assert entrar(cliente).status_code == 429
    # Otra IP (según el borde de Railway) sí puede entrar
    assert cliente.post("/api/sesion", json={"clave": CLAVE}, headers={"X-Real-IP": "10.0.0.9"}).status_code == 200


def test_rechaza_otro_origen(nube):
    cliente, _ = nube
    entrar(cliente)
    r = cliente.post("/api/pausa", json={"activo": True}, headers={"Origin": "https://malo.example"})
    assert r.status_code == 403
    assert cliente.post("/api/pausa", json={"activo": True}, headers={"Origin": "https://panel.test"}).status_code == 200


def test_cabeceras_de_seguridad(nube):
    cliente, _ = nube
    r = cliente.get("/api/salud")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY"
    assert "max-age" in r.headers["strict-transport-security"]


def test_en_la_nube_las_claves_no_se_editan(nube):
    cliente, config = nube
    entrar(cliente)
    r = cliente.post("/api/conexiones/claves", json={"valores": {"ANTHROPIC_API_KEY": "x"}})
    assert r.status_code == 403
    assert not config.env.exists()
    assert cliente.get("/api/conexiones").json()["nube"] is True


def test_agenda_desde_la_api(nube, monkeypatch):
    cliente, _ = nube
    entrar(cliente)
    estado = cliente.get("/api/agenda").json()
    assert estado["activa"] is False and len(estado["tareas"]) == len(agenda_mod.TAREAS)
    assert cliente.post("/api/agenda", json={"activa": True}).json()["activa"] is True
    assert cliente.post("/api/agenda/borrar-todo/correr").status_code == 404
    corridos = []
    monkeypatch.setattr(Agenda, "correr", lambda self, c, limite=20: corridos.append(c))
    assert cliente.post("/api/agenda/alertas/correr").status_code == 202


def test_agenda_pendientes_solo_en_su_ventana(tmp_path):
    a = Agenda(tmp_path / "agente.db", tmp_path / "n.yaml", tmp_path / "salida")
    lunes_1805 = datetime(2027, 1, 4, 18, 5, tzinfo=BOGOTA)
    assert a.pendientes(lunes_1805) == []  # apagada
    a.activar(True)
    assert [t.clave for t, _ in a.pendientes(lunes_1805)] == ["publicar"]
    # Ya corrida: no se repite
    t, cuando = a.pendientes(lunes_1805)[0]
    Base(a.db).guardar_ajuste(f"agenda_hecha:{agenda_mod._id(t)}", cuando.isoformat())
    assert a.pendientes(lunes_1805) == []
    # Más de dos horas tarde: se salta hasta mañana
    assert a.pendientes(datetime(2027, 1, 5, 12, 0, tzinfo=BOGOTA)) == []
    # «aprender» solo los lunes
    martes_0810 = datetime(2027, 1, 5, 8, 10, tzinfo=BOGOTA)
    assert "aprender" not in [t.clave for t, _ in a.pendientes(martes_0810)]
    assert "aprender" in [t.clave for t, _ in a.pendientes(datetime(2027, 1, 4, 8, 10, tzinfo=BOGOTA))]


def test_agenda_guarda_el_resultado(tmp_path, monkeypatch):
    a = Agenda(tmp_path / "agente.db", tmp_path / "n.yaml", tmp_path / "salida")

    class R:
        returncode, stdout, stderr = 0, "Sin alertas nuevas.", ""

    monkeypatch.setattr(agenda_mod.subprocess, "run", lambda *a, **k: R())
    a.correr("alertas")
    ultimo = a.estado()["ultimos"]["alertas"]
    assert ultimo["codigo"] == 0 and "Sin alertas" in ultimo["salida"]
    with pytest.raises(ValueError):
        a.correr("rm")


def test_main_no_abre_sin_clave_fuera_de_local(monkeypatch, tmp_path):
    from panel import __main__ as principal

    monkeypatch.delenv("PANEL_CLAVE", raising=False)
    monkeypatch.setattr(principal, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr("panel.api.WEB", tmp_path)
    assert principal.main(["--host", "0.0.0.0"]) == 1
    monkeypatch.setenv("PANEL_CLAVE", "corta")
    assert principal.main(["--host", "0.0.0.0"]) == 1
