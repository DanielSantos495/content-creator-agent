"""Estado de las cuentas conectadas (Instagram, Claude, R2) y escritura segura de claves en el .env."""

import os
import re
from pathlib import Path

CLAVE_ENV = re.compile(r"^[A-Z][A-Z0-9_]*$")
R2_VARS = ("R2_ENDPOINT", "R2_BUCKET", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_PUBLIC_URL")
EDITABLES = {"IG_ACCESS_TOKEN", "ANTHROPIC_API_KEY", *R2_VARS}

# Redes que el agente todavía no sabe publicar. Se muestran para que quede claro qué falta, sin botón de conectar.
PENDIENTES = [
    {"red": "facebook", "nombre": "Página de Facebook", "nota": "Usa la misma app de Meta; falta el publicador."},
    {"red": "threads", "nombre": "Threads", "nota": "API pública de Meta; falta adaptar el formato de texto."},
    {"red": "tiktok", "nombre": "TikTok", "nota": "Requiere video: llega con los reels animados (Fase 5)."},
]


def _oculto(valor):
    if not valor:
        return None
    return "••••" + valor[-4:] if len(valor) > 8 else "••••"


def estado():
    env = os.environ
    r2 = {v: bool(env.get(v)) for v in R2_VARS}
    return {
        "instagram": {"configurado": bool(env.get("IG_ACCESS_TOKEN")), "token": _oculto(env.get("IG_ACCESS_TOKEN"))},
        "claude": {"configurado": bool(env.get("ANTHROPIC_API_KEY")), "clave": _oculto(env.get("ANTHROPIC_API_KEY"))},
        "r2": {"configurado": all(r2.values()), "variables": r2, "url_publica": env.get("R2_PUBLIC_URL") or None},
        "limites": {
            "presupuesto_tokens_dia": int(env.get("PRESUPUESTO_TOKENS_DIA", 2_000_000)),
            "max_posts_dia": int(env.get("MAX_POSTS_DIA", 3)),
        },
        "pendientes": PENDIENTES,
    }


def escribir_env(ruta, valores):
    """Reemplaza o agrega claves en el .env sin tocar el resto de líneas. Solo claves conocidas."""
    for clave, valor in valores.items():
        if clave not in EDITABLES or not CLAVE_ENV.match(clave):
            raise ValueError(f"No se puede editar {clave} desde el panel.")
        if "\n" in valor or "\r" in valor:
            raise ValueError("El valor no puede tener saltos de línea.")
    ruta = Path(ruta)
    lineas = ruta.read_text(encoding="utf-8").splitlines() if ruta.exists() else []
    pendientes = dict(valores)
    for i, linea in enumerate(lineas):
        clave = linea.split("=", 1)[0].strip()
        if clave in pendientes:
            lineas[i] = f"{clave}={pendientes.pop(clave).strip()}"
    lineas += [f"{k}={v.strip()}" for k, v in pendientes.items()]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    try:
        ruta.chmod(0o600)
    except OSError:
        pass
    for clave, valor in valores.items():
        os.environ[clave] = valor.strip()


def probar_instagram():
    from publicador.instagram import Instagram

    token = os.environ.get("IG_ACCESS_TOKEN")
    if not token:
        raise ValueError("Falta el token de Instagram.")
    cuenta = Instagram(token).cuenta()
    return {"id": cuenta.get("id"), "usuario": cuenta.get("username")}


def probar_r2(raiz):
    from agente.almacenamiento import R2
    from publicador.instagram import validar_imagen

    url = R2().subir(Path(raiz) / "assets" / "prueba.jpg", "pruebas/prueba.jpg")
    validar_imagen(url)
    return {"url": url}
