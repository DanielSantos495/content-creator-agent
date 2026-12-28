"""Corre el flujo completo contra un servidor HTTP local que imita a Instagram."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from publicador import __main__ as cli
from publicador import instagram
from publicador.instagram import Instagram, InstagramError

TOKEN = "token-secreto"


@pytest.fixture
def servidor(monkeypatch):
    estado = {"llamadas": [], "codigos": ["IN_PROGRESS", "FINISHED"], "fallo": None}
    estado["cuentas"] = [{"id": "17", "username": "prueba"}]

    class Falso(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _atender(self, metodo, campos):
            ruta = urlparse(self.path).path.removeprefix("/v26.0/")
            estado["llamadas"].append((metodo, ruta, campos))
            if ruta == estado["fallo"]:
                return self._json(400, {"error": {"message": "Falló", "code": 100, "error_subcode": 7}})
            if ruta == "me/assigned_instagram_accounts":
                return self._json(200, {"data": estado["cuentas"]})
            if ruta == "17/media":
                return self._json(200, {"id": "c1"})
            if ruta == "c1":
                return self._json(200, {"status_code": estado["codigos"].pop(0), "status": "detalle"})
            if ruta == "17/media_publish":
                return self._json(200, {"id": "m1"})
            return self._json(200, {"permalink": "https://www.instagram.com/p/abc/"})

        def _json(self, codigo, cuerpo):
            self.send_response(codigo)
            self.end_headers()
            self.wfile.write(json.dumps(cuerpo).encode())

        def do_GET(self):
            self._atender("GET", {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()})

        def do_POST(self):
            cuerpo = self.rfile.read(int(self.headers["Content-Length"])).decode()
            self._atender("POST", {k: v[0] for k, v in parse_qs(cuerpo).items()})

    http = HTTPServer(("127.0.0.1", 0), Falso)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(instagram, "HOST", f"http://127.0.0.1:{http.server_port}")
    monkeypatch.setattr(instagram, "ESPERAS_SEGUNDOS", (0, 0, 0))
    monkeypatch.setattr(cli, "validar_imagen", lambda url: None)
    monkeypatch.setattr(cli, "load_dotenv", lambda ruta: None)
    monkeypatch.setenv("IG_ACCESS_TOKEN", TOKEN)
    monkeypatch.delenv("IG_API_VERSION", raising=False)
    yield estado
    http.shutdown()
    http.server_close()


ARGS = ["--imagen", "https://ejemplo.com/a.jpg", "--caption", "Hola ñ #uno"]


def rutas(estado):
    return [ruta for _, ruta, _ in estado["llamadas"]]


def test_publica(servidor, capsys):
    assert cli.main(ARGS + ["--alt", "una imagen"]) == 0
    assert rutas(servidor) == ["me/assigned_instagram_accounts", "17/media", "c1", "c1", "17/media_publish", "m1"]
    assert servidor["llamadas"][1][2] == {
        "image_url": "https://ejemplo.com/a.jpg",
        "caption": "Hola ñ #uno",
        "alt_text": "una imagen",
        "access_token": TOKEN,
    }
    assert servidor["llamadas"][4][2]["creation_id"] == "c1"
    assert "https://www.instagram.com/p/abc/" in capsys.readouterr().out


def test_verificar_no_publica(servidor):
    assert cli.main(ARGS + ["--verificar"]) == 0
    assert rutas(servidor) == ["me/assigned_instagram_accounts"]


@pytest.mark.parametrize("codigos", [["ERROR"], ["EXPIRED"], ["IN_PROGRESS"] * 3])
def test_no_publica_si_el_contenedor_no_termina(servidor, codigos):
    servidor["codigos"] = codigos
    assert cli.main(ARGS) == 1
    assert "17/media_publish" not in rutas(servidor)


def test_error_al_publicar_no_reintenta(servidor, capsys):
    servidor["fallo"] = "17/media_publish"
    assert cli.main(ARGS) == 1
    assert rutas(servidor).count("17/media_publish") == 1
    assert "Revisa el perfil" in capsys.readouterr().err


def test_post_publicado_sin_permalink_es_exito(servidor):
    servidor["fallo"] = "m1"
    assert cli.main(ARGS) == 0


def test_error_de_conexion_no_muestra_el_token(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setattr(instagram, "HOST", "http://127.0.0.1:1")
    with pytest.raises(InstagramError) as e:
        Instagram(TOKEN).cuenta()
    assert TOKEN not in str(e.value)


@pytest.mark.parametrize("cuentas", [[], [{"id": "1", "username": "a"}, {"id": "2", "username": "b"}]])
def test_exige_una_sola_cuenta(servidor, cuentas):
    servidor["cuentas"] = cuentas
    assert cli.main(ARGS) == 1
    assert rutas(servidor) == ["me/assigned_instagram_accounts"]


def test_sin_token(servidor, monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "")
    assert cli.main(ARGS) == 1
    assert servidor["llamadas"] == []


def test_caption_largo(servidor):
    assert cli.main(["--imagen", "https://ejemplo.com/a.jpg", "--caption", "a" * 2201]) == 1
    assert servidor["llamadas"] == []


def _respuesta_imagen(monkeypatch, contenido, codigo=200):
    class R:
        status_code = codigo
        headers = {"Content-Type": "image/png"}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def iter_content(self, n):
            return (contenido[i : i + n] for i in range(0, len(contenido), n))

    monkeypatch.setattr(instagram.requests, "get", lambda *a, **k: R())


def test_imagen_valida(monkeypatch):
    _respuesta_imagen(monkeypatch, b"\xff\xd8\xff" + b"0" * 100)
    instagram.validar_imagen("https://ejemplo.com/a.jpg")


@pytest.mark.parametrize(
    "contenido, codigo, mensaje",
    [
        (b"\x89PNG", 200, "solo acepta JPEG"),
        (b"", 404, "HTTP 404"),
        (b"\xff\xd8\xff" + b"0" * instagram.MAX_BYTES_IMAGEN, 200, "8 MB"),
    ],
)
def test_imagen_invalida(monkeypatch, contenido, codigo, mensaje):
    _respuesta_imagen(monkeypatch, contenido, codigo)
    with pytest.raises(InstagramError, match=mensaje):
        instagram.validar_imagen("https://ejemplo.com/a.jpg")
