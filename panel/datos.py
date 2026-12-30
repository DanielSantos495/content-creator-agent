"""Consultas de solo lectura sobre datos/agente.db para el panel.

No cambia el esquema: lee las tablas que crea agente.db.Base. Las métricas (tabla metrics) se leen con los
nombres de Instagram Insights y, para cada post, se usa la medición más tardía (mayor horas_desde_publicacion).
"""

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ESTADOS_COLA = ("revisado", "aprobado", "revisar_manual", "error")
# Nombre en Insights -> nombre en el panel. También se aceptan los nombres del panel tal cual.
METRICAS = {
    "reach": "alcance",
    "saved": "guardados",
    "shares": "compartidos",
    "likes": "me_gusta",
    "comments": "comentarios",
    "views": "vistas",
    "total_interactions": "interacciones",
    "follows": "seguidores",
    "profile_visits": "visitas_perfil",
}


def _fecha(texto):
    return datetime.fromisoformat(texto) if texto else None


def normalizar_metricas(datos):
    """Convierte el JSON guardado por el Analista en {alcance, guardados, ...} con enteros."""
    if isinstance(datos, str):
        datos = json.loads(datos or "{}")
    if isinstance(datos, list):  # respuesta cruda de Insights: [{"name": "reach", "values": [{"value": 10}]}]
        plano = {}
        for m in datos:
            valores = m.get("values") or [{}]
            plano[m.get("name")] = m.get("total_value", {}).get("value", valores[-1].get("value"))
        datos = plano
    salida = {}
    for clave, valor in (datos or {}).items():
        nombre = METRICAS.get(clave, clave)
        if nombre in METRICAS.values() and isinstance(valor, (int, float)):
            salida[nombre] = int(valor)
    return salida


def tasa_objetivo(m):
    """(guardados + compartidos) / alcance: la métrica objetivo del nicho."""
    alcance = m.get("alcance") or 0
    if not alcance:
        return None
    return (m.get("guardados", 0) + m.get("compartidos", 0)) / alcance


UMBRAL_BAJO = 0.75  # por debajo del 75 % de la mediana del periodo cuenta como bajo rendimiento


def _mediana(valores):
    v = sorted(valores)
    if not v:
        return None
    m = len(v) // 2
    return v[m] if len(v) % 2 else (v[m - 1] + v[m]) / 2


def bajo_rendimiento(medidos):
    """Posts con tasa o alcance por debajo del 75 % de la mediana del periodo, peores primero.

    Necesita al menos 5 posts medidos: con menos, la mediana no dice nada.
    """
    if len(medidos) < 5:
        return []
    med_tasa = _mediana([f["tasa"] for f in medidos if f["tasa"] is not None])
    med_alcance = _mediana([f["metricas"].get("alcance", 0) for f in medidos])
    salida = []
    for f in medidos:
        motivos = []
        if f["tasa"] is not None and med_tasa and f["tasa"] < med_tasa * UMBRAL_BAJO:
            motivos.append("tasa")
        alcance = f["metricas"].get("alcance", 0)
        if med_alcance and alcance < med_alcance * UMBRAL_BAJO:
            motivos.append("alcance")
        if motivos:
            salida.append({
                **f,
                "motivos": motivos,
                "vs_tasa": f["tasa"] / med_tasa - 1 if f["tasa"] is not None and med_tasa else None,
                "vs_alcance": alcance / med_alcance - 1 if med_alcance else None,
            })
    salida.sort(key=lambda f: (f["vs_tasa"] or 0) + (f["vs_alcance"] or 0))
    return {"mediana_tasa": med_tasa, "mediana_alcance": med_alcance, "posts": salida} if salida else []


class Datos:
    def __init__(self, base, nicho_nombre, zona="America/Bogota"):
        self.db = base
        self.con = base.con
        self.nicho = nicho_nombre
        self.zona = ZoneInfo(zona)

    def _filas(self, sql, *valores):
        return [dict(f) for f in self.con.execute(sql, valores).fetchall()]

    # Posts

    def _resumen_post(self, p):
        guion = json.loads(p["guion"]) if p.get("guion") else None
        revision = json.loads(p["revision"]) if p.get("revision") else None
        brief = json.loads(p["brief"]) if p.get("brief") else {}
        notas = {c["nombre"]: c["puntaje"] for c in revision["criterios"]} if revision else {}
        return {
            "id": p["id"],
            "estado": p["estado"],
            "tema": p["tema"],
            "formato": p["formato"],
            "pilar": p["pilar"],
            "gancho": p["gancho"],
            "voz": brief.get("voz", "base"),
            "tipo_gancho": brief.get("tipo_gancho"),
            "slides": len(guion["slides"]) if guion else 0,
            "titulo": guion["slides"][0]["titulo"] if guion else p["gancho"],
            "caption": guion["caption"] if guion else None,
            "diseno": (guion or {}).get("diseno"),
            "nota_revisor": min(notas.values()) if notas else None,
            "programado_para": p["programado_para"],
            "publicado": p["publicado"],
            "permalink": p["permalink"],
            "editado": bool(p["editado"]),
            "motivo_rechazo": p["motivo_rechazo"],
            "error": p["error"],
            "creado": p["creado"],
            "actualizado": p["actualizado"],
        }

    def posts(self, estados=None, limite=200):
        if estados:
            marcas = ",".join("?" * len(estados))
            filas = self._filas(
                f"SELECT * FROM posts WHERE nicho = ? AND estado IN ({marcas}) ORDER BY id DESC LIMIT ?",
                self.nicho, *estados, limite,
            )
        else:
            filas = self._filas("SELECT * FROM posts WHERE nicho = ? ORDER BY id DESC LIMIT ?", self.nicho, limite)
        return [self._resumen_post(p) for p in filas]

    def post(self, post_id):
        p = self.db.post(post_id)
        if not p or p["nicho"] != self.nicho:
            return None
        detalle = self._resumen_post(p)
        detalle["guion"] = json.loads(p["guion"]) if p["guion"] else None
        detalle["revision"] = json.loads(p["revision"]) if p["revision"] else None
        detalle["brief"] = json.loads(p["brief"]) if p["brief"] else None
        detalle["carpeta"] = p["carpeta"]
        detalle["metricas"] = self.metricas_por_post().get(post_id)
        if p["senal_id"]:
            s = self.con.execute("SELECT tema, url, fuente, evidencia FROM signals WHERE id = ?", (p["senal_id"],)).fetchone()
            detalle["senal"] = dict(s) if s else None
        return detalle

    def calendario(self, desde, hasta):
        """Posts aprobados con fecha y publicados entre desde y hasta (ISO en UTC)."""
        filas = self._filas(
            "SELECT * FROM posts WHERE nicho = ? AND ("
            " (estado IN ('aprobado', 'publicando') AND programado_para BETWEEN ? AND ?)"
            " OR (estado = 'publicado' AND publicado BETWEEN ? AND ?))"
            " ORDER BY COALESCE(publicado, programado_para)",
            self.nicho, desde, hasta, desde, hasta,
        )
        return [self._resumen_post(p) for p in filas]

    # Resumen de hoy

    def resumen(self, presupuesto, max_posts_dia):
        conteo = {f["estado"]: f["n"] for f in self._filas(
            "SELECT estado, COUNT(*) AS n FROM posts WHERE nicho = ? GROUP BY estado", self.nicho
        )}
        proximos = self._filas(
            "SELECT * FROM posts WHERE nicho = ? AND estado = 'aprobado' ORDER BY COALESCE(programado_para, '') LIMIT 5",
            self.nicho,
        )
        ultimo = self._filas(
            "SELECT * FROM posts WHERE nicho = ? AND estado = 'publicado' ORDER BY publicado DESC LIMIT 1", self.nicho
        )
        return {
            "pausado": self.db.pausado(),
            "estados": conteo,
            "por_aprobar": conteo.get("revisado", 0),
            "revisar_manual": conteo.get("revisar_manual", 0),
            "errores": conteo.get("error", 0),
            "tokens_hoy": self.db.tokens_hoy(),
            "presupuesto_tokens": presupuesto,
            "publicados_hoy": self.db.publicados_hoy(self.nicho),
            "max_posts_dia": max_posts_dia,
            "proximos": [self._resumen_post(p) for p in proximos],
            "ultimo_publicado": self._resumen_post(ultimo[0]) if ultimo else None,
            "senales_sin_usar": len(self.db.senales_sin_usar(self.nicho)),
        }

    # Resultados

    def metricas_por_post(self):
        filas = self._filas(
            "SELECT m.post_id, m.horas_desde_publicacion AS horas, m.datos FROM metrics m"
            " JOIN posts p ON p.id = m.post_id WHERE p.nicho = ? ORDER BY m.post_id, m.horas_desde_publicacion",
            self.nicho,
        )
        ultimas = {}
        for f in filas:  # ordenadas por horas: la última que queda es la más tardía
            ultimas[f["post_id"]] = {"horas": f["horas"], **normalizar_metricas(f["datos"])}
        return ultimas

    def resultados(self, dias=30):
        """Métricas por post publicado y cortes por pilar, formato, voz, paleta y hora para decidir."""
        ahora = datetime.now(timezone.utc)
        desde = (ahora - timedelta(days=dias)).isoformat(timespec="seconds")
        publicados = self._filas(
            "SELECT * FROM posts WHERE nicho = ? AND estado = 'publicado' AND publicado >= ? ORDER BY publicado",
            self.nicho, desde,
        )
        metricas = self.metricas_por_post()
        filas = []
        for p in publicados:
            r = self._resumen_post(p)
            m = metricas.get(p["id"])
            local = _fecha(p["publicado"]).astimezone(self.zona)
            r.update(metricas=m, tasa=tasa_objetivo(m) if m else None, hora=local.hour, dia=local.date().isoformat())
            filas.append(r)

        medidos = [f for f in filas if f["metricas"]]
        totales = defaultdict(int)
        for f in medidos:
            for k, v in f["metricas"].items():
                if k != "horas":
                    totales[k] += v

        serie = []
        for i in range(dias):
            dia = (ahora.astimezone(self.zona) - timedelta(days=dias - 1 - i)).date().isoformat()
            del_dia = [f for f in medidos if f["dia"] == dia]
            serie.append({
                "dia": dia,
                "posts": len([f for f in filas if f["dia"] == dia]),
                "alcance": sum(f["metricas"].get("alcance", 0) for f in del_dia),
                "guardados": sum(f["metricas"].get("guardados", 0) for f in del_dia),
                "compartidos": sum(f["metricas"].get("compartidos", 0) for f in del_dia),
            })

        def corte(clave, valor=lambda f, c: f[c]):
            grupos = defaultdict(list)
            for f in medidos:
                grupos[valor(f, clave) or "sin dato"].append(f)
            salida = []
            for nombre, grupo in grupos.items():
                tasas = [g["tasa"] for g in grupo if g["tasa"] is not None]
                salida.append({
                    "grupo": str(nombre),
                    "posts": len(grupo),
                    "tasa": sum(tasas) / len(tasas) if tasas else None,
                    "alcance_medio": sum(g["metricas"].get("alcance", 0) for g in grupo) / len(grupo),
                })
            return sorted(salida, key=lambda g: (g["tasa"] is None, -(g["tasa"] or 0)))

        franja = lambda f, c: f"{f['hora']:02d}:00"  # noqa: E731
        paleta = lambda f, c: (f["diseno"] or {}).get("paleta")  # noqa: E731
        tasas = [f["tasa"] for f in medidos if f["tasa"] is not None]
        return {
            "bajo_rendimiento": bajo_rendimiento(medidos),
            "anterior": self._periodo_anterior(dias, metricas),
            "dias": dias,
            "publicados": len(filas),
            "medidos": len(medidos),
            "totales": dict(totales),
            "tasa_media": sum(tasas) / len(tasas) if tasas else None,
            "serie": serie,
            "posts": list(reversed(filas)),
            "cortes": {
                "pilar": corte("pilar"),
                "formato": corte("formato"),
                "voz": corte("voz"),
                "paleta": corte("paleta", paleta),
                "hora": corte("hora", franja),
                "gancho": corte("tipo_gancho") if any(f["tipo_gancho"] for f in medidos) else [],
            },
            "seguidores": self.seguidores(dias),
        }

    def _periodo_anterior(self, dias, metricas):
        """Totales del periodo de igual largo justo antes, para comparar."""
        ahora = datetime.now(timezone.utc)
        hasta = (ahora - timedelta(days=dias)).isoformat(timespec="seconds")
        desde = (ahora - timedelta(days=2 * dias)).isoformat(timespec="seconds")
        ids = [f["id"] for f in self._filas(
            "SELECT id FROM posts WHERE nicho = ? AND estado = 'publicado' AND publicado >= ? AND publicado < ?",
            self.nicho, desde, hasta,
        )]
        medidos = [metricas[i] for i in ids if i in metricas]
        totales = defaultdict(int)
        for m in medidos:
            for k, v in m.items():
                if k != "horas":
                    totales[k] += v
        tasas = [t for t in (tasa_objetivo(m) for m in medidos) if t is not None]
        return {"publicados": len(ids), "medidos": len(medidos), "totales": dict(totales),
                "tasa_media": sum(tasas) / len(tasas) if tasas else None}

    def seguidores(self, dias):
        """Seguidores por día desde la tabla cuenta del Analista, si existe."""
        existe = self.con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'cuenta'").fetchone()
        if not existe:
            return []
        desde = (datetime.now(timezone.utc) - timedelta(days=dias)).date().isoformat()
        return self._filas(
            "SELECT substr(fecha, 1, 10) AS dia, MAX(seguidores) AS seguidores FROM cuenta WHERE nicho = ? AND fecha >= ?"
            " GROUP BY dia ORDER BY dia", self.nicho, desde,
        )

    # Aporte del agente

    def agente(self, dias=30):
        desde = (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat(timespec="seconds")
        posts = self._filas("SELECT * FROM posts WHERE nicho = ? AND creado >= ?", self.nicho, desde)
        por_estado = defaultdict(int)
        for p in posts:
            por_estado[p["estado"]] += 1
        rechazo_revisor = [p for p in posts if (p["motivo_rechazo"] or "").startswith("Revisor:")]
        rechazo_dueno = [p for p in posts if (p["motivo_rechazo"] or "").startswith("Daniel:")]
        publicados = [p for p in posts if p["estado"] == "publicado"]
        sin_editar = [p for p in publicados if not p["editado"]]
        pasaron_revisor = [p for p in posts if p["revision"] and not (p["motivo_rechazo"] or "").startswith("Revisor:")]

        criterios = defaultdict(list)
        datos_verificados = defaultdict(int)
        for p in posts:
            if not p["revision"]:
                continue
            r = json.loads(p["revision"])
            for c in r.get("criterios", []):
                criterios[c["nombre"]].append(c["puntaje"])
            for d in r.get("datos", []):
                datos_verificados[d["veredicto"]] += 1

        uso = self._filas(
            "SELECT agente, SUM(entrada) AS entrada, SUM(salida) AS salida, SUM(busquedas) AS busquedas, COUNT(*) AS llamadas"
            " FROM uso WHERE fecha >= ? GROUP BY agente ORDER BY SUM(entrada + salida) DESC", desde,
        )
        uso_diario = self._filas(
            "SELECT substr(fecha, 1, 10) AS dia, SUM(entrada + salida) AS tokens FROM uso WHERE fecha >= ?"
            " GROUP BY dia ORDER BY dia", desde,
        )
        senales = self._filas(
            "SELECT fuente, COUNT(*) AS n, SUM(usada) AS usadas FROM signals WHERE nicho = ? AND creado >= ? GROUP BY fuente",
            self.nicho, desde,
        )
        tokens_total = sum(u["entrada"] + u["salida"] for u in uso)
        listos = len(pasaron_revisor)
        return {
            "dias": dias,
            "embudo": {
                "ideas": len(posts),
                "pasaron_revisor": listos,
                "aprobados_por_ti": len([p for p in posts if p["estado"] in ("aprobado", "publicando", "publicado")]),
                "publicados": len(publicados),
            },
            "por_estado": dict(por_estado),
            "publicados_sin_editar": len(sin_editar),
            "tasa_sin_editar": len(sin_editar) / len(publicados) if publicados else None,
            "meta_sin_editar": 0.7,
            "rechazos_revisor": len(rechazo_revisor),
            "rechazos_tuyos": [
                {"id": p["id"], "tema": p["tema"], "motivo": p["motivo_rechazo"].removeprefix("Daniel:").strip()}
                for p in sorted(rechazo_dueno, key=lambda p: p["id"], reverse=True)
            ],
            "criterios": {k: sum(v) / len(v) for k, v in criterios.items()},
            "datos_verificados": dict(datos_verificados),
            "uso": uso,
            "uso_diario": uso_diario,
            "tokens_total": tokens_total,
            "tokens_por_post_listo": tokens_total / listos if listos else None,
            "senales": senales,
            "aprendizajes": self._filas(
                "SELECT texto, creado FROM learnings WHERE nicho = ? AND vigente = 1 ORDER BY id DESC", self.nicho
            ),
            "hipotesis": self._filas(
                "SELECT enunciado, variable, estado, evidencia FROM hypotheses WHERE nicho = ? ORDER BY id DESC", self.nicho
            ),
        }
