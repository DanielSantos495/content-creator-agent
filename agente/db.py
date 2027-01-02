"""Memoria del agente: una base SQLite con las tablas del plan.

Estados de un post: idea -> revisado -> aprobado -> publicando -> publicado.
Salidas laterales: descartado (no pasó al Revisor o lo rechazaste), error (falló varias veces)
y revisar_manual (se cortó la publicación y no se sabe si salió).
"""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS signals (
    id INTEGER PRIMARY KEY,
    nicho TEXT NOT NULL,
    fuente TEXT NOT NULL,
    tema TEXT NOT NULL,
    resumen TEXT NOT NULL,
    url TEXT NOT NULL,
    evidencia TEXT NOT NULL,
    pilar TEXT,
    traccion TEXT,
    usada INTEGER NOT NULL DEFAULT 0,
    creado TEXT NOT NULL,
    UNIQUE (nicho, url)
);
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY,
    nicho TEXT NOT NULL,
    estado TEXT NOT NULL,
    tema TEXT NOT NULL,
    formato TEXT NOT NULL,
    pilar TEXT,
    gancho TEXT,
    brief TEXT NOT NULL,
    senal_id INTEGER REFERENCES signals(id),
    guion TEXT,
    revision TEXT,
    carpeta TEXT,
    intentos INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    motivo_rechazo TEXT,
    programado_para TEXT,
    ig_media_id TEXT,
    permalink TEXT,
    publicado TEXT,
    editado INTEGER NOT NULL DEFAULT 0,
    hipotesis_id INTEGER,
    creado TEXT NOT NULL,
    actualizado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS uso (
    id INTEGER PRIMARY KEY,
    fecha TEXT NOT NULL,
    agente TEXT NOT NULL,
    entrada INTEGER NOT NULL,
    salida INTEGER NOT NULL,
    busquedas INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
-- Tablas de la Fase 4 (Analista y motor de decisión). Se crean ya para no migrar después.
CREATE TABLE IF NOT EXISTS metrics (
    id INTEGER PRIMARY KEY,
    post_id INTEGER NOT NULL REFERENCES posts(id),
    horas_desde_publicacion INTEGER NOT NULL,
    datos TEXT NOT NULL,
    creado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hypotheses (
    id INTEGER PRIMARY KEY,
    nicho TEXT NOT NULL,
    enunciado TEXT NOT NULL,
    variable TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'abierta',
    evidencia TEXT,
    creado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS learnings (
    id INTEGER PRIMARY KEY,
    nicho TEXT NOT NULL,
    texto TEXT NOT NULL,
    vigente INTEGER NOT NULL DEFAULT 1,
    creado TEXT NOT NULL
);
-- Una foto diaria de la cuenta (seguidores, publicaciones) para ver la tendencia en el panel.
CREATE TABLE IF NOT EXISTS cuenta (
    id INTEGER PRIMARY KEY,
    nicho TEXT NOT NULL,
    fecha TEXT NOT NULL,
    seguidores INTEGER,
    publicaciones INTEGER,
    datos TEXT NOT NULL,
    UNIQUE (nicho, fecha)
);
"""


def ahora():
    return datetime.now(timezone.utc)


def iso(momento):
    return momento.astimezone(timezone.utc).isoformat(timespec="seconds")


def inicio_del_dia_local():
    """Medianoche de hoy en la hora del computador, en UTC. Los límites diarios se cuentan desde ahí."""
    local = datetime.now().astimezone()
    return iso(local.replace(hour=0, minute=0, second=0, microsecond=0))


class Base:
    def __init__(self, ruta):
        if str(ruta) != ":memory:":
            Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(ruta)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(ESQUEMA)
        self._migrar()

    def _migrar(self):
        """Columnas agregadas después de crear la base: se suman sin perder datos."""
        columnas = {f["name"] for f in self.con.execute("PRAGMA table_info(signals)")}
        if "traccion" not in columnas:
            self._ejecutar("ALTER TABLE signals ADD COLUMN traccion TEXT")

    def _ejecutar(self, sql, *valores):
        with self.con:
            return self.con.execute(sql, valores)

    # Ajustes e interruptor de emergencia
    def pausado(self):
        fila = self.con.execute("SELECT valor FROM ajustes WHERE clave = 'pausa'").fetchone()
        return bool(fila and fila["valor"] == "1")

    def pausar(self, activo):
        self._ejecutar(
            "INSERT INTO ajustes (clave, valor) VALUES ('pausa', ?) ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
            "1" if activo else "0",
        )

    def ajuste(self, clave):
        fila = self.con.execute("SELECT valor FROM ajustes WHERE clave = ?", (clave,)).fetchone()
        return fila["valor"] if fila else None

    def guardar_ajuste(self, clave, valor):
        self._ejecutar(
            "INSERT INTO ajustes (clave, valor) VALUES (?, ?) ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
            clave, valor,
        )

    # Uso de tokens
    def registrar_uso(self, agente, entrada, salida, busquedas=0):
        self._ejecutar(
            "INSERT INTO uso (fecha, agente, entrada, salida, busquedas) VALUES (?, ?, ?, ?, ?)",
            iso(ahora()), agente, entrada, salida, busquedas,
        )

    def tokens_hoy(self):
        fila = self.con.execute(
            "SELECT COALESCE(SUM(entrada + salida), 0) AS t FROM uso WHERE fecha >= ?", (inicio_del_dia_local(),)
        ).fetchone()
        return fila["t"]

    # Señales
    def guardar_senales(self, nicho, senales):
        """Guarda las señales nuevas y devuelve cuántas entraron. Una URL ya vista se ignora."""
        nuevas = 0
        for s in senales:
            cur = self._ejecutar(
                "INSERT OR IGNORE INTO signals (nicho, fuente, tema, resumen, url, evidencia, pilar, traccion, creado)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                nicho, s["fuente"], s["tema"], s["resumen"], s["url"], s["evidencia"], s.get("pilar"),
                s.get("traccion"), iso(ahora()),
            )
            nuevas += cur.rowcount
        return nuevas

    def senales_sin_usar(self, nicho, dias=7):
        desde = iso(ahora() - timedelta(days=dias))
        return [dict(f) for f in self.con.execute(
            "SELECT * FROM signals WHERE nicho = ? AND usada = 0 AND creado >= ? ORDER BY id DESC", (nicho, desde)
        ).fetchall()]

    def hay_senales_de_hoy(self, nicho):
        return self.con.execute(
            "SELECT 1 FROM signals WHERE nicho = ? AND creado >= ? LIMIT 1", (nicho, inicio_del_dia_local())
        ).fetchone() is not None

    # Posts
    def crear_post(self, nicho, brief, senal_id=None):
        momento = iso(ahora())
        cur = self._ejecutar(
            "INSERT INTO posts (nicho, estado, tema, formato, pilar, gancho, brief, senal_id, hipotesis_id, creado, actualizado)"
            " VALUES (?, 'idea', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            nicho, brief["tema"], brief["formato"], brief.get("pilar"), brief.get("gancho"),
            json.dumps(brief, ensure_ascii=False), senal_id, brief.get("hipotesis_id"), momento, momento,
        )
        if senal_id:
            self._ejecutar("UPDATE signals SET usada = 1 WHERE id = ?", senal_id)
        return cur.lastrowid

    def actualizar(self, post_id, **campos):
        for clave in ("brief", "guion", "revision"):
            if clave in campos and not isinstance(campos[clave], (str, type(None))):
                campos[clave] = json.dumps(campos[clave], ensure_ascii=False)
        campos["actualizado"] = iso(ahora())
        columnas = ", ".join(f"{c} = ?" for c in campos)
        self._ejecutar(f"UPDATE posts SET {columnas} WHERE id = ?", *campos.values(), post_id)

    def post(self, post_id):
        fila = self.con.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
        return dict(fila) if fila else None

    def posts(self, nicho, estados, limite=100):
        marcas = ",".join("?" * len(estados))
        return [dict(f) for f in self.con.execute(
            f"SELECT * FROM posts WHERE nicho = ? AND estado IN ({marcas}) ORDER BY id LIMIT ?",
            (nicho, *estados, limite),
        ).fetchall()]

    def historial(self, nicho, limite=30):
        """Últimos posts que pasaron de idea, para que el Estratega no repita temas."""
        return [dict(f) for f in self.con.execute(
            "SELECT id, tema, formato, pilar, gancho, json_extract(brief, '$.voz') AS voz,"
            " json_extract(brief, '$.tipo_gancho') AS tipo_gancho, estado, motivo_rechazo FROM posts"
            " WHERE nicho = ? ORDER BY id DESC LIMIT ?", (nicho, limite)
        ).fetchall()]

    def ultimo_diseno(self, nicho):
        """Paleta, papel y composición del último post renderizado, para no repetirlos en el siguiente."""
        f = self.con.execute(
            "SELECT json_extract(guion, '$.diseno') FROM posts WHERE nicho = ? AND json_extract(guion, '$.diseno') IS NOT NULL"
            " ORDER BY id DESC LIMIT 1", (nicho,)
        ).fetchone()
        return json.loads(f[0]) if f else None

    def listos_para_publicar(self, nicho):
        return [dict(f) for f in self.con.execute(
            "SELECT * FROM posts WHERE nicho = ? AND estado = 'aprobado'"
            " AND (programado_para IS NULL OR programado_para <= ?) ORDER BY COALESCE(programado_para, actualizado)",
            (nicho, iso(ahora())),
        ).fetchall()]

    def vigentes_de_hoy(self, nicho):
        """Posts creados hoy que siguen en camino (no descartados ni con error)."""
        return self.con.execute(
            "SELECT COUNT(*) AS n FROM posts WHERE nicho = ? AND creado >= ?"
            " AND estado NOT IN ('descartado', 'error')", (nicho, inicio_del_dia_local())
        ).fetchone()["n"]

    def publicados_hoy(self, nicho):
        return self.con.execute(
            "SELECT COUNT(*) AS n FROM posts WHERE nicho = ? AND publicado >= ?", (nicho, inicio_del_dia_local())
        ).fetchone()["n"]

    # Fase 4: métricas, hipótesis y aprendizajes
    def guardar_metrica(self, post_id, horas, datos):
        self._ejecutar(
            "INSERT INTO metrics (post_id, horas_desde_publicacion, datos, creado) VALUES (?, ?, ?, ?)",
            post_id, horas, json.dumps(datos, ensure_ascii=False), iso(ahora()),
        )

    def horas_medidas(self, post_id):
        return {f[0] for f in self.con.execute(
            "SELECT horas_desde_publicacion FROM metrics WHERE post_id = ?", (post_id,)
        ).fetchall()}

    def publicados_con_metricas(self, nicho, horas):
        """Posts publicados con su medición a esas horas (datos ya decodificados), del más viejo al más nuevo."""
        filas = self.con.execute(
            "SELECT p.*, m.datos AS metricas FROM posts p JOIN metrics m ON m.post_id = p.id"
            " WHERE p.nicho = ? AND p.estado = 'publicado' AND m.horas_desde_publicacion = ?"
            " ORDER BY p.publicado", (nicho, horas),
        ).fetchall()
        return [{**dict(f), "metricas": json.loads(f["metricas"]), "brief": json.loads(f["brief"])} for f in filas]

    def guardar_cuenta(self, nicho, fecha, seguidores, publicaciones, datos):
        self._ejecutar(
            "INSERT INTO cuenta (nicho, fecha, seguidores, publicaciones, datos) VALUES (?, ?, ?, ?, ?)"
            " ON CONFLICT(nicho, fecha) DO UPDATE SET seguidores = excluded.seguidores,"
            " publicaciones = excluded.publicaciones, datos = excluded.datos",
            nicho, fecha, seguidores, publicaciones, json.dumps(datos, ensure_ascii=False),
        )

    def aprendizajes(self, nicho):
        return [f["texto"] for f in self.con.execute(
            "SELECT texto FROM learnings WHERE nicho = ? AND vigente = 1 ORDER BY id", (nicho,)
        ).fetchall()]

    def reemplazar_aprendizajes(self, nicho, textos):
        """Los aprendizajes viejos quedan como historia (vigente = 0); los nuevos son los que se usan."""
        momento = iso(ahora())
        with self.con:
            self.con.execute("UPDATE learnings SET vigente = 0 WHERE nicho = ?", (nicho,))
            self.con.executemany(
                "INSERT INTO learnings (nicho, texto, creado) VALUES (?, ?, ?)", [(nicho, t, momento) for t in textos]
            )

    def hipotesis(self, nicho, estados=("abierta",)):
        marcas = ",".join("?" * len(estados))
        return [dict(f) for f in self.con.execute(
            f"SELECT * FROM hypotheses WHERE nicho = ? AND estado IN ({marcas}) ORDER BY id", (nicho, *estados)
        ).fetchall()]

    def crear_hipotesis(self, nicho, enunciado, variable):
        return self._ejecutar(
            "INSERT INTO hypotheses (nicho, enunciado, variable, creado) VALUES (?, ?, ?, ?)",
            nicho, enunciado, variable, iso(ahora()),
        ).lastrowid

    def actualizar_hipotesis(self, hipotesis_id, estado, evidencia):
        self._ejecutar("UPDATE hypotheses SET estado = ?, evidencia = ? WHERE id = ?", estado, evidencia, hipotesis_id)
