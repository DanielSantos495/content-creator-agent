"""Base de datos, bucle de herramientas y reglas de cada agente, sin llamar a la API."""

import json
from datetime import timedelta
from types import SimpleNamespace as NS

import pytest

from agente import estratega, investigador
from agente.db import Base, ahora
from agente.llm import Claude, LLMError, PresupuestoAgotado, json_final
from agente.revisor import Revision
from creador.guion import cargar_nicho

NICHO = cargar_nicho("nichos/peludos-es.yaml")
PILAR = NICHO["pilares"][0]


def senal(url="https://reddit.com/r/dogs/comments/1", pilar=PILAR):
    return {"tema": "t", "resumen": "r", "fuente": "reddit", "url": url, "evidencia": "200 votos", "pilar": pilar,
            "traccion": "alta"}


def brief(**extra):
    return {"tema": "Juegos para gatos", "pilar": PILAR, "formato": "carrusel", "gancho": "g", "angulo": "a", "voz": "base",
            "tipo_gancho": "lista", **extra}


@pytest.fixture
def db():
    return Base(":memory:")


# Base de datos

def test_senales_sin_duplicados(db):
    assert db.guardar_senales("p", [senal(), senal(), senal("https://otra")]) == 2
    assert db.guardar_senales("p", [senal()]) == 0
    assert db.hay_senales_de_hoy("p") and not db.hay_senales_de_hoy("otro")
    assert len(db.senales_sin_usar("p")) == 2


def test_post_marca_la_senal_usada(db):
    db.guardar_senales("p", [senal()])
    sid = db.senales_sin_usar("p")[0]["id"]
    pid = db.crear_post("p", brief(), sid)
    assert db.post(pid)["estado"] == "idea"
    assert db.senales_sin_usar("p") == []


def test_interruptor(db):
    assert not db.pausado()
    db.pausar(True)
    assert db.pausado()
    db.pausar(False)
    assert not db.pausado()


def test_programados(db):
    a = db.crear_post("p", brief())
    b = db.crear_post("p", brief())
    db.actualizar(a, estado="aprobado")
    db.actualizar(b, estado="aprobado", programado_para=(ahora() + timedelta(hours=2)).isoformat())
    assert [p["id"] for p in db.listos_para_publicar("p")] == [a]


def test_tokens_del_dia(db):
    db.registrar_uso("x", 100, 50)
    db.registrar_uso("y", 10, 5, busquedas=2)
    assert db.tokens_hoy() == 165


# Bucle de herramientas

def respuesta(stop, contenido=(), container=None):
    uso = NS(input_tokens=10, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0,
             server_tool_use=NS(web_search_requests=1))
    return NS(stop_reason=stop, content=list(contenido), usage=uso,
              container=NS(id=container) if container else None)


class ClienteFalso:
    def __init__(self, respuestas):
        self.respuestas = list(respuestas)
        self.pedidos = []
        self.beta = NS(messages=NS(create=self._crear))

    def _crear(self, **p):
        self.pedidos.append({**p, "messages": list(p["messages"])})
        return self.respuestas.pop(0)


def texto(t):
    return NS(type="text", text=t)


def test_bucle_ejecuta_herramientas_y_reanuda_pausas(db):
    uso = NS(type="tool_use", id="t1", name="leer_rss", input={"url": "u"})
    falla = NS(type="tool_use", id="t2", name="leer_rss", input={"url": "mala"})
    cliente = ClienteFalso([
        respuesta("pause_turn", [texto("buscando")], container="cont1"),
        respuesta("tool_use", [uso, falla]),
        respuesta("end_turn", [texto("{}")]),
    ])

    def ejecutar(nombre, entrada):
        if entrada["url"] == "mala":
            raise ValueError("feed no permitido")
        return "contenido"

    claude = Claude(db, 10_000, cliente)
    final = claude.bucle("inv", mensajes=[{"role": "user", "content": "hola"}], herramientas=[], ejecutar=ejecutar, max_tokens=100)
    assert final.stop_reason == "end_turn"
    assert cliente.pedidos[1]["container"] == "cont1"
    assert len(cliente.pedidos[1]["messages"]) == 2  # pausa: se reenvía con lo que llevaba
    resultados = cliente.pedidos[2]["messages"][-1]["content"]
    assert resultados[0] == {"type": "tool_result", "tool_use_id": "t1", "content": "contenido", "is_error": False}
    assert resultados[1]["is_error"] and "no permitido" in resultados[1]["content"]
    assert cliente.pedidos[0]["model"] == "claude-opus-5-6"
    assert cliente.pedidos[0]["fallbacks"] == "default"
    assert cliente.pedidos[0]["output_config"]["effort"] == "medium"
    assert db.tokens_hoy() == 45


def test_bucle_limite_de_pasos(db):
    cliente = ClienteFalso([respuesta("pause_turn")] * 3)
    with pytest.raises(LLMError, match="máximo de 3 pasos"):
        Claude(db, 10_000, cliente).bucle("inv", mensajes=[], herramientas=[], max_pasos=3)


def test_presupuesto(db):
    db.registrar_uso("x", 900, 200)
    with pytest.raises(PresupuestoAgotado):
        Claude(db, 1_000, ClienteFalso([])).crear("x", messages=[])


def test_json_final_valida():
    with pytest.raises(LLMError, match="rechazó"):
        json_final(respuesta("refusal"), Revision)
    with pytest.raises(LLMError, match="esquema"):
        json_final(respuesta("end_turn", [texto('{"criterios": 3}')]), Revision)


# Agentes

class ClaudeFijo:
    """Devuelve siempre el mismo JSON, como si Claude hubiera terminado."""

    def __init__(self, datos):
        self.r = respuesta("end_turn", [texto(json.dumps(datos))])
        self.pedidos = []

    def bucle(self, agente, **p):
        self.pedidos.append(p)
        return self.r

    def crear(self, agente, **p):
        self.pedidos.append(p)
        return self.r


def test_investigador_filtra_senales():
    claude = ClaudeFijo({"senales": [senal(), senal(), senal("ftp://x"), senal("https://b", pilar="otro")]})
    assert [s["url"] for s in investigador.investigar(claude, NICHO)] == ["https://reddit.com/r/dogs/comments/1"]
    nombres = [h["name"] for h in claude.pedidos[0]["herramientas"]]
    assert nombres == ["web_search", "web_fetch"]  # sin feeds en el nicho no se ofrece leer_rss


def test_normalizar_url_de_espejos_de_reddit():
    n = investigador.normalizar_url
    assert n("https://lr.eu.psf.lt/r/dogs/comments/abc/titulo/") == "https://www.reddit.com/r/dogs/comments/abc/titulo"
    assert n("https://www.reddit.com/r/cats/comments/x/y") == "https://www.reddit.com/r/cats/comments/x/y"
    assert n("https://lr.eu.psf.lt/r/dogs/rising") is None  # listado, no un hilo
    assert n("https://www.reddit.com/r/dogs") is None
    assert n("ftp://x") is None
    assert n("https://www.akc.org/expert-advice/x/") == "https://www.akc.org/expert-advice/x/"


def test_investigador_solo_lee_feeds_del_nicho(monkeypatch):
    nicho = {**NICHO, "fuentes": {**NICHO["fuentes"], "rss": ["https://feed.ejemplo/rss"]}}
    claude = ClaudeFijo({"senales": []})
    investigador.investigar(claude, nicho)
    ejecutar = claude.pedidos[0]["ejecutar"]
    monkeypatch.setattr(investigador, "leer_rss", lambda url: "ok")
    assert ejecutar("leer_rss", {"url": "https://feed.ejemplo/rss"}) == "ok"
    with pytest.raises(ValueError):
        ejecutar("leer_rss", {"url": "https://otro"})


def test_leer_rss(monkeypatch):
    xml = b"""<rss><channel><item><title>Perros</title><link>https://a/1</link><pubDate>hoy</pubDate></item></channel></rss>"""
    monkeypatch.setattr(investigador.requests, "get", lambda *a, **k: NS(content=xml, raise_for_status=lambda: None))
    assert investigador.leer_rss("https://a/rss") == "- Perros | https://a/1 | hoy"


def test_estratega_limpia_briefs():
    plan = {"briefs": [
        {**brief(), "senal_id": 99, "hipotesis_id": 7, "justificacion": "j"},
        {**brief(pilar="inventado"), "senal_id": None, "hipotesis_id": None, "justificacion": "j"},
    ]}
    briefs = estratega.planear(ClaudeFijo(plan), NICHO, [{"id": 1, **senal()}], [], cantidad=2)
    assert len(briefs) == 1 and briefs[0]["senal_id"] is None and briefs[0]["hipotesis_id"] is None


def revision(puntaje=5, veredicto="confirmado", correcciones=()):
    return Revision.model_validate({
        "criterios": [{"nombre": n, "puntaje": puntaje, "comentario": "c"}
                      for n in ("veracidad", "tono", "gancho", "legibilidad", "riesgos")],
        "datos": [{"afirmacion": "dato", "veredicto": veredicto, "fuente": None}],
        "correcciones": list(correcciones),
    })


def test_revisor_umbral():
    assert revision(4).aprobado
    assert not revision(3).aprobado
    assert not revision(5, "dudoso").aprobado
    incompleta = revision(5)
    incompleta.criterios.pop()
    assert not incompleta.aprobado
    assert "Dato dudoso: dato. Quítalo o corrígelo." in revision(5, "dudoso").motivos()


def test_ritmo_del_estratega_cuenta_formatos_y_voces():
    from agente.estratega import ritmo

    historial = [
        {"formato": "carrusel", "voz": "base", "pilar": "a", "estado": "publicado"},
        {"formato": "post_unico", "voz": "base", "pilar": "b", "estado": "descartado"},  # no salió: no cuenta
        {"formato": "carrusel", "voz": "base", "pilar": "a", "estado": "publicado"},
        {"formato": "carrusel", "voz": "peludo", "pilar": "c", "estado": "publicado"},
        {"formato": "post_unico", "voz": "base", "pilar": "c", "estado": "publicado"},
    ]
    texto = ritmo(historial)
    assert "último post_unico: 3." in texto and "Toca un post_unico" in texto
    assert "última voz peludo: 2." in texto and "Toca voz peludo" not in texto


def test_nicho_texto_sin_linea_grafica():
    from agente.llm import nicho_texto

    texto = nicho_texto({"slug": "x", "estilo_visual": {"paletas": {}}, "pilares": ["a"]})
    assert "estilo_visual" not in texto and "pilares" in texto
