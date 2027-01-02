"""API del panel: lee la base del agente y el niche pack, y expone las acciones de la cola de aprobación.

En local escucha en 127.0.0.1. En la nube (Railway) exige PANEL_CLAVE y corre la agenda diaria.
Aprobar no publica: deja el post listo para «python -m agente publicar», igual que la línea de comandos.
"""

import os
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import sqlite3

from agente.db import ESQUEMA, Base, iso
from panel import conexiones, nicho as nicho_mod
from panel.agenda import COMANDOS, Agenda
from panel.seguridad import COOKIE, Acceso, instalar, ip_cliente
from panel.datos import Datos

RAIZ = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent / "web" / "dist"


class BasePanel(Base):
    """La misma base del agente, pero usable desde los hilos del servidor (una conexión por petición)."""

    def __init__(self, ruta):
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(ruta, check_same_thread=False, timeout=10)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(ESQUEMA)


@dataclass
class Config:
    db: Path
    nicho: Path
    env: Path
    zona: str = "America/Bogota"
    salida: Path = RAIZ / "salida"
    clave: str | None = None  # PANEL_CLAVE: sin ella no hay login (solo para 127.0.0.1)
    nube: bool = False  # en la nube las claves viven en las variables de Railway, no en un .env

    @property
    def nombre(self):
        return self.nicho.stem


class Aprobar(BaseModel):
    para: datetime | None = Field(default=None, description="Fecha y hora con zona; vacío = próxima publicación")


class Rechazar(BaseModel):
    motivo: str = Field(min_length=3, max_length=500)


class Programar(BaseModel):
    para: datetime | None


class Pausa(BaseModel):
    activo: bool


class Claves(BaseModel):
    valores: dict[str, str]


class Sesion(BaseModel):
    clave: str = Field(max_length=200)


class Activa(BaseModel):
    activa: bool


def crear_app(config: Config):
    app = FastAPI(title="Panel del agente", docs_url=None, redoc_url=None, openapi_url=None)
    acceso = Acceso(config.clave, https=config.nube)
    instalar(app, acceso)
    agenda = Agenda(config.db, config.nicho, config.salida, config.zona)
    app.state.agenda = agenda

    def base():
        b = BasePanel(config.db)
        try:
            yield b
        finally:
            b.con.close()

    def datos(b: Base = Depends(base)):
        return Datos(b, config.nombre, config.zona)

    def limites():
        return conexiones.estado()["limites"]

    @app.exception_handler(nicho_mod.NichoInvalido)
    def _nicho_invalido(_, e):
        return JSONResponse({"detail": str(e)}, status_code=422)

    # Sesión

    @app.get("/api/salud")
    def salud():
        return {"ok": True}

    @app.get("/api/sesion")
    def ver_sesion(request: Request):
        return {"requiere": acceso.activo, "autenticado": acceso.valida(request.cookies.get(COOKIE))}

    @app.post("/api/sesion")
    def entrar(cuerpo: Sesion, request: Request):
        if not acceso.activo:
            return {"autenticado": True}
        ip = ip_cliente(request)
        if acceso.bloqueado(ip):
            raise HTTPException(429, "Demasiados intentos. Espera 15 minutos.")
        if not acceso.comprobar(ip, cuerpo.clave):
            time.sleep(0.5)
            raise HTTPException(401, "Contraseña incorrecta.")
        r = JSONResponse({"autenticado": True})
        acceso.poner_cookie(r)
        return r

    @app.delete("/api/sesion")
    def salir():
        r = JSONResponse({"autenticado": False})
        acceso.quitar_cookie(r)
        return r

    # Lectura

    @app.get("/api/resumen")
    def resumen(b: Base = Depends(base), d: Datos = Depends(datos)):
        lim = limites()
        return {
            **d.resumen(lim["presupuesto_tokens_dia"], lim["max_posts_dia"]),
            "nicho": config.nombre,
            "demo": os.environ.get("PANEL_DEMO") == "1",
            "nube": config.nube,
            "alertas": alertas(b, config.nombre, lim["presupuesto_tokens_dia"]),
        }

    @app.get("/api/posts")
    def posts(estados: str | None = None, d: Datos = Depends(datos)):
        return d.posts(estados.split(",") if estados else None)

    @app.get("/api/posts/{post_id}")
    def post(post_id: int, d: Datos = Depends(datos)):
        p = d.post(post_id)
        if not p:
            raise HTTPException(404, f"No existe el post {post_id}.")
        return p

    @app.get("/api/posts/{post_id}/slides/{n}")
    def slide(post_id: int, n: int, b: Base = Depends(base)):
        p = b.post(post_id)
        if not p or not p["carpeta"] or p["nicho"] != config.nombre:
            raise HTTPException(404)
        archivo = Path(p["carpeta"]) / f"slide-{n}.jpg"
        if not archivo.is_file():
            raise HTTPException(404)
        return FileResponse(archivo, media_type="image/jpeg", headers={"Cache-Control": "no-cache"})

    @app.get("/api/calendario")
    def calendario(desde: datetime, hasta: datetime, d: Datos = Depends(datos)):
        return d.calendario(iso(desde), iso(hasta))

    @app.get("/api/resultados")
    def resultados(dias: int = 30, d: Datos = Depends(datos)):
        return d.resultados(max(7, min(dias, 365)))

    @app.get("/api/agente")
    def agente(dias: int = 30, d: Datos = Depends(datos)):
        return d.agente(max(7, min(dias, 365)))

    # Cola de aprobación

    @app.post("/api/posts/{post_id}/aprobar")
    def aprobar(post_id: int, cuerpo: Aprobar, b: Base = Depends(base)):
        from agente.pipeline import ColaError, aprobar as aprobar_post

        if cuerpo.para and cuerpo.para.tzinfo is None:
            raise HTTPException(422, "La fecha necesita zona horaria.")
        if cuerpo.para and cuerpo.para < datetime.now(timezone.utc) - timedelta(minutes=1):
            raise HTTPException(422, "Esa hora ya pasó.")
        try:
            aprobar_post(b, post_id, cuerpo.para)
        except ColaError as e:
            raise HTTPException(409, str(e)) from None
        return {"ok": True}

    @app.post("/api/posts/{post_id}/rechazar")
    def rechazar(post_id: int, cuerpo: Rechazar, b: Base = Depends(base)):
        from agente.pipeline import ColaError, rechazar as rechazar_post

        try:
            rechazar_post(b, post_id, cuerpo.motivo.strip())
        except ColaError as e:
            raise HTTPException(409, str(e)) from None
        return {"ok": True}

    @app.post("/api/posts/{post_id}/programar")
    def programar(post_id: int, cuerpo: Programar, b: Base = Depends(base)):
        """Cambia la hora de un post ya aprobado (o la quita para que salga en la próxima publicación)."""
        p = b.post(post_id)
        if not p or p["estado"] != "aprobado":
            raise HTTPException(409, f"El post {post_id} no está aprobado.")
        if cuerpo.para and cuerpo.para.tzinfo is None:
            raise HTTPException(422, "La fecha necesita zona horaria.")
        b.actualizar(post_id, programado_para=iso(cuerpo.para) if cuerpo.para else None)
        return {"ok": True}

    @app.post("/api/pausa")
    def pausa(cuerpo: Pausa, b: Base = Depends(base)):
        b.pausar(cuerpo.activo)
        return {"pausado": b.pausado()}

    # Nicho y prompts

    @app.get("/api/nicho")
    def ver_nicho():
        n = nicho_mod.leer(config.nicho)
        return {"archivo": str(config.nicho.relative_to(RAIZ) if config.nicho.is_relative_to(RAIZ) else config.nicho), "nicho": n}

    @app.get("/api/nicho/prompts")
    def ver_prompts():
        return nicho_mod.prompts(nicho_mod.leer(config.nicho))

    @app.put("/api/nicho")
    def editar_nicho(cambios: dict):
        return {"nicho": nicho_mod.guardar(config.nicho, cambios)}

    # Conexiones

    @app.get("/api/conexiones")
    def ver_conexiones():
        return {**conexiones.estado(), "nube": config.nube}

    @app.post("/api/conexiones/claves")
    def guardar_claves(cuerpo: Claves):
        if config.nube:
            raise HTTPException(403, "En la nube las claves se cambian en Railway > Variables.")
        try:
            conexiones.escribir_env(config.env, {k: v for k, v in cuerpo.valores.items() if v.strip()})
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        return {**conexiones.estado(), "nube": config.nube}

    @app.post("/api/conexiones/instagram/probar")
    def probar_instagram():
        try:
            return conexiones.probar_instagram()
        except Exception as e:  # el mensaje de la Graph API le sirve al dueño para arreglar el token
            raise HTTPException(502, str(e)) from None

    @app.post("/api/conexiones/r2/probar")
    def probar_r2():
        try:
            return conexiones.probar_r2(RAIZ)
        except Exception as e:
            raise HTTPException(502, str(e)) from None

    # Agenda diaria

    @app.get("/api/agenda")
    def ver_agenda():
        return agenda.estado()

    @app.post("/api/agenda")
    def activar_agenda(cuerpo: Activa):
        agenda.activar(cuerpo.activa)
        return agenda.estado()

    @app.post("/api/agenda/{comando}/correr", status_code=202)
    def correr_tarea(comando: str):
        if comando not in COMANDOS:
            raise HTTPException(404, "Esa tarea no existe.")
        if not agenda.correr_en_fondo(comando):
            raise HTTPException(409, f"Ya está corriendo «{agenda.corriendo}». Espera a que termine.")
        return agenda.estado()

    # Interfaz web (compilada con «npm run build» en panel/web)

    if WEB.exists():
        app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

        @app.get("/{ruta:path}", include_in_schema=False)
        def spa(ruta: str):
            archivo = (WEB / ruta).resolve()
            if ruta and archivo.is_file() and archivo.is_relative_to(WEB):
                return FileResponse(archivo)
            return FileResponse(WEB / "index.html")

    return app


def alertas(b, nombre, presupuesto):
    """Alertas del agente (agente.alertas, si ya existe en esta versión). Sin llamar a Instagram."""
    try:
        from agente import alertas as modulo
    except ImportError:
        return []
    try:
        return [{"clave": a.clave, "nivel": a.nivel, "texto": a.texto} for a in modulo.revisar(b, nombre, presupuesto)]
    except Exception:
        return []


def config_desde_entorno():
    return Config(
        db=Path(os.environ.get("PANEL_DB", RAIZ / "datos" / "agente.db")),
        nicho=Path(os.environ.get("PANEL_NICHO", RAIZ / "nichos" / "peludos-es.yaml")),
        env=Path(os.environ.get("PANEL_ENV", RAIZ / ".env")),
        zona=os.environ.get("PANEL_ZONA", "America/Bogota"),
        salida=Path(os.environ.get("PANEL_SALIDA", RAIZ / "salida")),
        clave=os.environ.get("PANEL_CLAVE") or None,
        nube=os.environ.get("PANEL_NUBE") == "1",
    )
