"""Acceso al panel cuando está en internet: una sola contraseña (PANEL_CLAVE), cookie firmada y cabeceras seguras.

Sin PANEL_CLAVE el panel solo puede escuchar en 127.0.0.1 (ver __main__.py).
"""

import hashlib
import hmac
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse

COOKIE = "panel_sesion"
DURACION = 14 * 24 * 3600  # dos semanas
MIN_LARGO = 12
VENTANA = 15 * 60
MAX_FALLOS_IP = 5
MAX_FALLOS_TOTAL = 30
ABIERTAS = {"/api/sesion", "/api/salud"}
SEGURO = {"GET", "HEAD", "OPTIONS"}

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
)


class Acceso:
    def __init__(self, clave: str | None, https: bool):
        self.clave = clave
        self.https = https
        # La llave de firma sale de la contraseña: cambiarla cierra todas las sesiones abiertas.
        self._llave = hashlib.sha256(b"panel-sesion:" + clave.encode()).digest() if clave else b""
        self._fallos = defaultdict(deque)

    @property
    def activo(self):
        return bool(self.clave)

    def _firma(self, vence: str):
        return hmac.new(self._llave, vence.encode(), hashlib.sha256).hexdigest()

    def emitir(self):
        vence = str(int(time.time()) + DURACION)
        return f"{vence}.{self._firma(vence)}"

    def valida(self, cookie: str | None):
        if not self.activo:
            return True
        if not cookie or "." not in cookie:
            return False
        vence, firma = cookie.split(".", 1)
        return vence.isdigit() and int(vence) > time.time() and hmac.compare_digest(firma, self._firma(vence))

    def _limpiar(self, ahora):
        for ip in list(self._fallos):
            cola = self._fallos[ip]
            while cola and cola[0] < ahora - VENTANA:
                cola.popleft()
            if not cola:
                del self._fallos[ip]

    def bloqueado(self, ip):
        ahora = time.time()
        self._limpiar(ahora)
        total = sum(len(c) for c in self._fallos.values())
        return len(self._fallos.get(ip, ())) >= MAX_FALLOS_IP or total >= MAX_FALLOS_TOTAL

    def comprobar(self, ip, intento: str):
        ok = hmac.compare_digest(hashlib.sha256(intento.encode()).digest(), hashlib.sha256(self.clave.encode()).digest())
        if not ok:
            self._fallos[ip].append(time.time())
        return ok

    def poner_cookie(self, respuesta):
        respuesta.set_cookie(COOKIE, self.emitir(), max_age=DURACION, httponly=True, secure=self.https, samesite="strict", path="/")

    def quitar_cookie(self, respuesta):
        respuesta.delete_cookie(COOKIE, path="/", httponly=True, secure=self.https, samesite="strict")


def ip_cliente(request: Request):
    # Railway pone la IP real del visitante en X-Forwarded-For; en local no hay proxy.
    reenviada = request.headers.get("x-forwarded-for")
    if reenviada:
        return reenviada.split(",")[0].strip()
    return request.client.host if request.client else "?"


def mismo_origen(request: Request):
    """Bloquea peticiones que cambian datos desde otra página (CSRF), además de la cookie SameSite=Strict."""
    origen = request.headers.get("origin")
    if not origen:
        return True
    return origen.split("://", 1)[-1] == request.headers.get("host")


def instalar(app, acceso: Acceso):
    @app.middleware("http")
    async def proteger(request: Request, siguiente):
        ruta = request.url.path
        if ruta.startswith("/api/"):
            if request.method not in SEGURO and not mismo_origen(request):
                return JSONResponse({"detail": "Origen no permitido."}, status_code=403)
            if ruta not in ABIERTAS and not acceso.valida(request.cookies.get(COOKIE)):
                return JSONResponse({"detail": "Inicia sesión."}, status_code=401)
        respuesta = await siguiente(request)
        respuesta.headers["Content-Security-Policy"] = CSP
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Referrer-Policy"] = "no-referrer"
        respuesta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if ruta.startswith("/api/"):
            respuesta.headers.setdefault("Cache-Control", "no-store")
        if acceso.https:
            respuesta.headers["Strict-Transport-Security"] = "max-age=31536000"
        return respuesta
