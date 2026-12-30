"""Pipeline diario, cola de aprobación y publicación, con agentes simulados."""

import json
from pathlib import Path

import pytest

from agente import pipeline
from agente.db import Base
from creador.guion import EJEMPLOS, cargar_nicho
from creador.modelos import Guion
from tests.test_agente import ClienteFalso, brief, revision, senal

NICHO = cargar_nicho("nichos/peludos-es.yaml")
CARRUSEL = Guion.model_validate_json((EJEMPLOS / "gato-aburrido.json").read_text(encoding="utf-8"))
UNICO = Guion.model_validate_json((EJEMPLOS / "perro-bostezo.json").read_text(encoding="utf-8"))


class ClaudeNulo:
    cliente = ClienteFalso([])

    def verificar_presupuesto(self):
        pass

    def registrar(self, *a):
        pass


def renderizar_falso(guion, nicho, carpeta):
    for i in range(len(guion.slides)):
        (carpeta / f"slide-{i + 1}.jpg").write_bytes(b"\xff\xd8\xff")


def agentes(revisiones, guion=CARRUSEL, briefs=None, investigar=None):
    pedidos = []
    revisiones = list(revisiones)

    def crear(pedido):
        pedidos.append(pedido)
        if isinstance(guion, Exception):
            raise guion
        return guion

    return pedidos, {
        "investigar": investigar or (lambda claude, nicho: [senal()]),
        "planear": lambda claude, nicho, senales, historial, n, contexto=None: (briefs or [brief(senal_id=senales[0]["id"] if senales else None)])[:n],
        "crear": crear,
        "revisar": lambda claude, nicho, g: revisiones.pop(0),
        "renderizar": renderizar_falso,
    }


@pytest.fixture
def db():
    return Base(":memory:")


def test_diario_deja_el_post_en_cola(db, tmp_path):
    _, a = agentes([revision(5)])
    informe = pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    assert informe.senales_nuevas == 1 and informe.en_cola == [1]
    post = db.post(1)
    assert post["estado"] == "revisado"
    assert len(list(Path(post["carpeta"]).glob("slide-*.jpg"))) == 6
    assert db.senales_sin_usar("p") == []


def test_diario_no_investiga_dos_veces_el_mismo_dia(db, tmp_path):
    llamadas = []
    _, a = agentes([revision(5), revision(5)], investigar=lambda c, n: llamadas.append(1) or [senal(f"https://x/{len(llamadas)}")])
    pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    segundo = pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    assert len(llamadas) == 1
    assert segundo.en_cola == []  # ya hay un post de hoy en la cola


def test_reemplaza_un_post_descartado(db, tmp_path):
    _, a = agentes([revision(1)] * 3 + [revision(5)])
    pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    segundo = pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    assert segundo.en_cola == [2]


def test_diario_reescribe_con_las_correcciones(db, tmp_path):
    pedidos, a = agentes([revision(3, correcciones=["Quita la cifra"]), revision(5)])
    pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    assert len(pedidos) == 2
    assert "Quita la cifra" in pedidos[1] and "<guion_anterior>" in pedidos[1]
    assert db.post(1)["estado"] == "revisado"


def test_diario_descarta_si_no_mejora(db, tmp_path):
    pedidos, a = agentes([revision(2, correcciones=["mal"])] * 3)
    informe = pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    assert len(pedidos) == pipeline.MAX_REESCRITURAS + 1
    assert informe.descartados == [1]
    assert db.post(1)["estado"] == "descartado" and "Revisor" in db.post(1)["motivo_rechazo"]


def test_diario_exige_el_formato_del_brief(db, tmp_path):
    pedidos, a = agentes([revision(5)], guion=UNICO)  # el brief pide carrusel
    pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    assert "El formato debe ser carrusel" in pedidos[1]
    assert db.post(1)["estado"] == "descartado"


def test_diario_reintenta_errores_y_luego_se_rinde(db, tmp_path):
    _, a = agentes([], guion=RuntimeError("API caída"))
    for _ in range(pipeline.MAX_INTENTOS):
        informe = pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
        assert informe.errores
    assert db.post(1)["estado"] == "error" and db.post(1)["intentos"] == 3
    assert len(db.posts("p", ["idea", "error"])) == 1  # no se crean ideas nuevas mientras reintenta


def preparar(db, tmp_path, guion=CARRUSEL):
    _, a = agentes([revision(5)], guion=guion, briefs=[brief(formato=guion.formato)])
    pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    return 1


def test_aprobar_y_rechazar(db, tmp_path):
    pid = preparar(db, tmp_path)
    pipeline.aprobar(db, pid)
    assert db.post(pid)["estado"] == "aprobado"
    with pytest.raises(pipeline.ColaError):
        pipeline.aprobar(db, pid)
    pipeline.rechazar(db, pid, "no me gusta el tono")
    assert db.post(pid)["motivo_rechazo"] == "Daniel: no me gusta el tono"
    assert db.historial("p")[0]["motivo_rechazo"] == "Daniel: no me gusta el tono"


def test_editar_obliga_a_rehacer(db, tmp_path):
    pid = preparar(db, tmp_path)
    archivo = Path(db.post(pid)["carpeta"]) / "guion.json"
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    datos["caption"] = "Caption corregido a mano"
    archivo.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(pipeline.ColaError, match="rehacer"):
        pipeline.aprobar(db, pid)
    pipeline.rehacer_render(db, NICHO, pid, render=renderizar_falso)
    pipeline.aprobar(db, pid)
    post = db.post(pid)
    assert post["editado"] == 1 and json.loads(post["guion"])["caption"] == "Caption corregido a mano"


class IGFalso:
    def __init__(self, falla_en=None):
        self.llamadas = []
        self.falla_en = falla_en

    def cuenta(self):
        return {"id": "17"}

    def publicar_carrusel(self, cuenta, urls, caption):
        self.llamadas.append(("carrusel", urls, caption))
        if self.falla_en == "publicar":
            raise RuntimeError("se cortó")
        return "m1"

    def publicar_imagen(self, cuenta, url, caption, alt):
        self.llamadas.append(("imagen", url, caption, alt))
        return "m2"

    def permalink(self, media_id):
        return f"https://instagram.com/p/{media_id}"


class AlmacenFalso:
    def __init__(self, falla=False):
        self.falla = falla

    def subir(self, archivo, clave):
        if self.falla:
            raise RuntimeError("R2 caído")
        return f"https://cdn.ejemplo/{clave}"


def test_publica_carrusel(db, tmp_path):
    pipeline.aprobar(db, preparar(db, tmp_path))
    ig = IGFalso()
    assert pipeline.publicar(db, "p", ig, AlmacenFalso(), 3) == [(1, "https://instagram.com/p/m1")]
    tipo, urls, caption = ig.llamadas[0]
    assert tipo == "carrusel" and urls[0] == "https://cdn.ejemplo/posts/1/slide-1.jpg" and len(urls) == 6
    assert caption.endswith(" ".join(CARRUSEL.hashtags))
    assert db.post(1)["estado"] == "publicado" and db.publicados_hoy("p") == 1


def test_publica_imagen_suelta(db, tmp_path):
    pipeline.aprobar(db, preparar(db, tmp_path, UNICO))
    ig = IGFalso()
    pipeline.publicar(db, "p", ig, AlmacenFalso(), 3)
    assert ig.llamadas[0][0] == "imagen" and ig.llamadas[0][3] == UNICO.texto_alternativo


def test_interruptor_detiene_la_publicacion(db, tmp_path):
    pipeline.aprobar(db, preparar(db, tmp_path))
    db.pausar(True)
    ig = IGFalso()
    with pytest.raises(pipeline.ColaError, match="pausa"):
        pipeline.publicar(db, "p", ig, AlmacenFalso(), 3)
    assert ig.llamadas == [] and db.post(1)["estado"] == "aprobado"


def test_respeta_el_maximo_diario(db, tmp_path):
    pipeline.aprobar(db, preparar(db, tmp_path))
    assert pipeline.publicar(db, "p", IGFalso(), AlmacenFalso(), 0) == []


def test_corte_al_publicar_pide_revision_manual(db, tmp_path):
    pipeline.aprobar(db, preparar(db, tmp_path))
    ig = IGFalso(falla_en="publicar")
    assert pipeline.publicar(db, "p", ig, AlmacenFalso(), 3) == []
    assert db.post(1)["estado"] == "revisar_manual"
    pipeline.publicar(db, "p", ig, AlmacenFalso(), 3)
    assert len(ig.llamadas) == 1  # no se reintenta solo


def test_fallo_al_subir_deja_el_post_aprobado(db, tmp_path):
    pipeline.aprobar(db, preparar(db, tmp_path))
    ig = IGFalso()
    pipeline.publicar(db, "p", ig, AlmacenFalso(falla=True), 3)
    assert ig.llamadas == [] and db.post(1)["estado"] == "aprobado" and "R2" in db.post(1)["error"]


def test_r2_sube_y_devuelve_url_publica(tmp_path):
    from agente.almacenamiento import R2, AlmacenamientoError

    entorno = {"R2_ENDPOINT": "https://x.r2.cloudflarestorage.com", "R2_BUCKET": "b", "R2_ACCESS_KEY_ID": "k",
               "R2_SECRET_ACCESS_KEY": "s", "R2_PUBLIC_URL": "https://img.ejemplo.com/"}
    subidas = []

    class S3:
        def put_object(self, **p):
            subidas.append({**p, "Body": p["Body"].read()})

    img = tmp_path / "slide-1.jpg"
    img.write_bytes(b"\xff\xd8\xff")
    assert R2(S3(), entorno).subir(img, "posts/1/slide-1.jpg") == "https://img.ejemplo.com/posts/1/slide-1.jpg"
    assert subidas == [{"Bucket": "b", "Key": "posts/1/slide-1.jpg", "Body": b"\xff\xd8\xff", "ContentType": "image/jpeg"}]
    with pytest.raises(AlmacenamientoError, match="R2_BUCKET"):
        R2(S3(), {**entorno, "R2_BUCKET": ""})


def test_probar_r2(monkeypatch, capsys):
    from agente import __main__ as cli
    from agente import almacenamiento
    from publicador import instagram

    class R2Falso:
        def subir(self, archivo, clave):
            assert archivo.exists()
            return f"https://img.ejemplo.com/{clave}"

    monkeypatch.setattr(almacenamiento, "R2", R2Falso)
    monkeypatch.setattr(instagram, "validar_imagen", lambda url: None)
    assert cli.main(["--db", ":memory:", "probar-r2"]) == 0
    assert "https://img.ejemplo.com/pruebas/prueba.jpg" in capsys.readouterr().out


def test_r2_error_de_credenciales(tmp_path):
    from agente.almacenamiento import R2, AlmacenamientoError

    class S3:
        def put_object(self, **p):
            raise RuntimeError("InvalidAccessKeyId")

    entorno = {v: "https://x" for v in ("R2_ENDPOINT", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_URL")}
    img = tmp_path / "a.jpg"
    img.write_bytes(b"x")
    with pytest.raises(AlmacenamientoError, match="InvalidAccessKeyId"):
        R2(S3(), entorno).subir(img, "k")


def test_cada_post_lleva_un_diseno_distinto_al_anterior(db, tmp_path):
    anterior = {"paleta": "naranja", "papel": "liso", "composicion": "clasica"}
    viejo = db.crear_post("p", brief())
    db.actualizar(viejo, estado="publicado", guion={"diseno": anterior})
    db.con.execute("UPDATE posts SET creado = '2026-01-01T00:00:00+00:00' WHERE id = ?", (viejo,))  # fue otro día
    _, a = agentes([revision(5)], guion=CARRUSEL.model_copy(deep=True))
    pipeline.diario(db, ClaudeNulo(), NICHO, "p", tmp_path, agentes=a)
    nuevo = db.ultimo_diseno("p")
    assert nuevo and all(nuevo[k] != anterior[k] for k in anterior)
    guardado = json.loads((tmp_path / "post-2" / "guion.json").read_text(encoding="utf-8"))
    assert guardado["diseno"] == nuevo
