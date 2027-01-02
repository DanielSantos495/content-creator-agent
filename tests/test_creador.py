"""El guion se prueba con el SDK real contra un servidor local que imita la API de Claude."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import anthropic
import pytest
from pydantic import ValidationError

from creador import __main__ as cli
from creador.guion import EJEMPLOS, CreadorError, cargar_nicho, construir_sistema, crear_guion
from creador.modelos import Guion
from creador.render import VISUAL

NICHO = cargar_nicho(cli.RAIZ / "nichos" / "peludos-es.yaml")
BUENO = json.loads((EJEMPLOS / "cola-perro.json").read_text(encoding="utf-8"))


def con_slide(indice, **cambios):
    guion = json.loads(json.dumps(BUENO))
    guion["slides"][indice].update(cambios)
    return guion


@pytest.fixture
def claude(monkeypatch):
    estado = {"pedidos": [], "respuestas": []}

    class Falso(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            estado["pedidos"].append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            guion, fin = estado["respuestas"].pop(0)
            cuerpo = {
                "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
                "content": [{"type": "text", "text": json.dumps(guion)}] if guion else [],
                "stop_reason": fin, "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            }
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(cuerpo).encode())

    http = HTTPServer(("127.0.0.1", 0), Falso)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "prueba")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{http.server_port}")
    yield estado
    http.shutdown()
    http.server_close()


def test_los_ejemplos_cumplen_el_contrato():
    rutas = list(EJEMPLOS.glob("*.json"))
    assert len(rutas) >= 2
    for ruta in rutas:
        Guion.model_validate_json(ruta.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "guion",
    [
        con_slide(0, tipo="contenido"),
        con_slide(5, tipo="contenido"),
        con_slide(1, texto=""),
        con_slide(1, titulo="a" * 61),
        con_slide(0, titulo="a" * 51),
        con_slide(5, texto="a" * 121),
        {**BUENO, "hashtags": ["#a", "#b", "sin numeral"]},
        {**BUENO, "slides": BUENO["slides"][:1]},
    ],
)
def test_rechaza_guiones_que_rompen_la_plantilla(guion):
    with pytest.raises(ValidationError):
        Guion.model_validate(guion)


def test_el_prompt_lleva_nicho_y_ejemplos():
    sistema = construir_sistema(NICHO)
    assert "dar diagnósticos, dosis o tratamientos veterinarios" in sistema
    assert sistema.count("<ejemplo>") == len(list(EJEMPLOS.glob("*.json"))) == 4


def test_crea_guion(claude):
    claude["respuestas"] = [(BUENO, "end_turn")]
    assert crear_guion("la cola", NICHO).animal == "perro"
    pedido = claude["pedidos"][0]
    assert pedido["messages"][0]["content"] == "Tema: la cola"
    assert pedido["output_config"]["format"]["type"] == "json_schema"
    assert pedido["output_config"]["effort"] == "medium"


def test_corrige_un_guion_fuera_de_limites(claude):
    claude["respuestas"] = [(con_slide(1, titulo="a" * 61), "end_turn"), (BUENO, "end_turn")]
    crear_guion("la cola", NICHO)
    assert "slides.1.titulo" in claude["pedidos"][1]["messages"][0]["content"]


@pytest.mark.parametrize("fin, pedidos", [("refusal", 1), ("schema_enforcement_failed", 2)])
def test_falla_sin_guion_util(claude, fin, pedidos):
    claude["respuestas"] = [(None, fin)] * 2
    with pytest.raises(CreadorError):
        crear_guion("la cola", NICHO)
    assert len(claude["pedidos"]) == pedidos


def test_un_tema_fallido_no_detiene_los_demas(claude, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "renderizar", lambda *a: None)
    claude["respuestas"] = [(None, "refusal"), (BUENO, "end_turn")]
    temas = tmp_path / "temas.txt"
    temas.write_text("Malo\n\n¿Qué dice la cola?\n", encoding="utf-8")
    assert cli.main(["--temas", str(temas), "--salida", str(tmp_path)]) == 1
    assert (tmp_path / "que-dice-la-cola" / "guion.json").exists()


@pytest.mark.skipif(not (VISUAL / "node_modules").exists(), reason="falta npm install en visual/")
def test_renderiza_jpeg_para_instagram(tmp_path):
    (tmp_path / "slide-9.jpg").write_bytes(b"viejo")
    ruta = tmp_path / "guion.json"
    ruta.write_text(json.dumps(BUENO), encoding="utf-8")
    assert cli.main(["--render", str(ruta)]) == 0
    slides = sorted(p.name for p in tmp_path.glob("slide-*.jpg"))
    assert slides == [f"slide-{i}.jpg" for i in range(1, 7)]
    assert Path(tmp_path / "slide-1.jpg").read_bytes()[:3] == b"\xff\xd8\xff"


@pytest.mark.skipif(not (VISUAL / "node_modules").exists(), reason="falta npm install en visual/")
def test_renderiza_post_unico(tmp_path):
    ruta = tmp_path / "guion.json"
    ruta.write_text((EJEMPLOS / "perro-bostezo.json").read_text(encoding="utf-8"), encoding="utf-8")
    assert cli.main(["--render", str(ruta)]) == 0
    assert [p.name for p in tmp_path.glob("slide-*.jpg")] == ["slide-1.jpg"]


def test_post_unico_exige_un_solo_slide():
    datos = json.loads((EJEMPLOS / "perro-bostezo.json").read_text(encoding="utf-8"))
    Guion.model_validate(datos)
    with pytest.raises(ValidationError):
        Guion.model_validate({**datos, "slides": datos["slides"] * 2})
    with pytest.raises(ValidationError):
        Guion.model_validate({**datos, "formato": "carrusel"})


def test_pedido_desde_brief_incluye_correcciones():
    brief = {"tema": "Bostezos", "formato": "post_unico", "pilar": "p", "gancho": "g", "angulo": "a"}
    from creador.guion import pedido_desde_brief

    assert pedido_desde_brief(brief).startswith("Tema: Bostezos\nFormato: post_unico")
    con = pedido_desde_brief(brief, ["Quita X"], Guion.model_validate_json((EJEMPLOS / "perro-bostezo.json").read_text()))
    assert "- Quita X" in con and "<guion_anterior>" in con


def test_pedido_lleva_la_voz():
    from creador.guion import pedido_desde_brief

    assert "Voz: peludo" in pedido_desde_brief({"tema": "t", "formato": "post_unico", "voz": "peludo"})
    assert "Voz: base" in pedido_desde_brief({"tema": "t", "formato": "carrusel"})


def test_listas_de_dibujos_coinciden_con_la_plantilla():
    import re

    from creador import modelos

    ts = (VISUAL / "dibujos.tsx").read_text(encoding="utf-8")
    for nombre in ("POSES_PERRO", "POSES_GATO", "COLAS", "OBJETOS"):
        bloque = re.search(rf"export const {nombre} = \[(.*?)\] as const", ts, re.S).group(1)
        assert tuple(re.findall(r'"(\w+)"', bloque)) == getattr(modelos, nombre), nombre


def test_no_repite_la_misma_pose_en_slides_seguidos():
    datos = json.loads((EJEMPLOS / "cola-perro.json").read_text(encoding="utf-8"))
    for s in datos["slides"][1:4]:
        s["dibujo"] = {"pose": "echado"}
    poses = [s.dibujo.pose for s in Guion.model_validate(datos).slides[1:4]]
    assert all(a != b for a, b in zip(poses, poses[1:]))


def test_diseno_no_repite_nada_del_post_anterior():
    from creador.diseno import elegir_diseno

    estilo = NICHO["estilo_visual"]
    anterior = elegir_diseno(estilo, semilla=1)
    for semilla in range(30):
        nuevo = elegir_diseno(estilo, anterior, semilla=semilla)
        assert all(nuevo[k] != anterior[k] for k in anterior)
        assert nuevo["paleta"] in estilo["paletas"]
        anterior = nuevo


def test_pedido_desde_brief_con_tipo_de_gancho_y_aprendizajes():
    from creador.guion import pedido_desde_brief

    texto = pedido_desde_brief({"tema": "t", "formato": "carrusel", "tipo_gancho": "lista"}, aprendizajes=["Las listas rinden"])
    assert "Tipo de gancho: lista" in texto and "- Las listas rinden" in texto
