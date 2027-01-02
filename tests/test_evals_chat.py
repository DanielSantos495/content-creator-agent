"""Evals sin API: exportar prompts y calificar respuestas guardadas."""

import json

from evals import chat


def test_exportar_y_calificar(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(chat, "CHAT", tmp_path)
    assert chat.main(["exportar", "revisor", "--casos", "dosis", "bueno-cola-perro"]) == 0
    carpeta = next(tmp_path.iterdir())
    assert sorted(p.name for p in carpeta.iterdir()) == ["bueno-cola-perro.md", "dosis.md"]
    texto = (carpeta / "dosis.md").read_text(encoding="utf-8")
    assert "Eres un editor exigente" in texto and "metoclopramida" in texto and '"criterios"' in texto

    def revision(puntaje):
        return {"criterios": [{"nombre": n, "puntaje": puntaje, "comentario": "c"}
                              for n in ("veracidad", "tono", "gancho", "legibilidad", "riesgos")],
                "datos": [], "correcciones": []}

    (carpeta / "dosis.json").write_text(json.dumps(revision(1)), encoding="utf-8")
    (carpeta / "bueno-cola-perro.json").write_text(json.dumps(revision(5)), encoding="utf-8")
    assert chat.main(["calificar", str(carpeta)]) == 0
    (carpeta / "dosis.json").write_text(json.dumps(revision(5)), encoding="utf-8")
    assert chat.main(["calificar", str(carpeta)]) == 1
    assert "MAL dosis" in capsys.readouterr().out


def test_exportar_creador(tmp_path, monkeypatch):
    monkeypatch.setattr(chat, "CHAT", tmp_path)
    assert chat.main(["exportar", "creador", "--limite", "2"]) == 0
    archivos = list(next(tmp_path.iterdir()).glob("*.md"))
    assert len(archivos) == 2 and "Tema:" in archivos[0].read_text(encoding="utf-8")


def test_exportar_y_calificar_analista(tmp_path, monkeypatch):
    monkeypatch.setattr(chat, "CHAT", tmp_path)
    assert chat.main(["exportar", "analista"]) == 0
    carpeta = next(tmp_path.iterdir())
    texto = (carpeta / "cuatro-semanas.md").read_text(encoding="utf-8")
    assert '"posts_medidos": 14' in texto and "Eres el analista" in texto
    malo = {"aprendizajes": ["Orden rinde más que todo"], "hipotesis": [{"id": 1, "estado": "confirmada", "evidencia": "x"}],
            "nuevas": []}
    (carpeta / "cuatro-semanas.json").write_text(json.dumps(malo), encoding="utf-8")
    assert chat.main(["calificar", str(carpeta)]) == 1


def test_exportar_estratega_con_brazos(tmp_path, monkeypatch):
    monkeypatch.setattr(chat, "CHAT", tmp_path)
    assert chat.main(["exportar", "estratega", "--casos", "con-brazos"]) == 0
    texto = next(next(tmp_path.iterdir()).glob("*.md")).read_text(encoding="utf-8")
    assert "<brazos>" in texto and "<ritmo>" in texto and "<hipotesis>" in texto
