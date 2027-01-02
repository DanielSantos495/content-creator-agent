"""Cliente mínimo de la API de Instagram (Unified login) para publicar una imagen.

Publicar son tres pasos: crear un contenedor con la URL de la imagen, esperar a que
Instagram termine de procesarlo y publicarlo.
"""

import time

import requests

HOST = "https://graph.facebook.com"
VERSION_POR_DEFECTO = "v26.0"
MAX_CAPTION = 2200
MAX_ALT_TEXT = 1000
MAX_BYTES_IMAGEN = 8 * 1024 * 1024
MAX_ITEMS_CARRUSEL = 10
# Métricas de un post del feed (imagen o carrusel). Piden el permiso instagram_manage_insights.
# Los hijos de un carrusel no tienen métricas: se piden al carrusel completo.
METRICAS_POST = ("reach", "saved", "shares", "likes", "comments", "views", "total_interactions", "follows", "profile_visits")
# Meta recomienda consultar el estado una vez por minuto, máximo 5 minutos.
# Las imágenes suelen estar listas enseguida, por eso la primera espera es corta.
ESPERAS_SEGUNDOS = (5, 60, 60, 60, 60, 60)


class InstagramError(Exception):
    pass


def validar_textos(caption, alt_text=None):
    if len(caption) > MAX_CAPTION:
        raise InstagramError(f"El caption tiene {len(caption)} caracteres; el máximo es {MAX_CAPTION}.")
    if alt_text and len(alt_text) > MAX_ALT_TEXT:
        raise InstagramError(f"El texto alternativo tiene {len(alt_text)} caracteres; el máximo es {MAX_ALT_TEXT}.")


def validar_imagen(url):
    """Comprueba que la imagen sea pública, JPEG y de máximo 8 MB."""
    if not url.startswith("https://"):
        raise InstagramError("La imagen debe estar en una URL pública https://.")
    try:
        with requests.get(url, stream=True, timeout=30) as r:
            estado = r.status_code
            tipo = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
            inicio = b""
            total = 0
            if estado == 200:
                for bloque in r.iter_content(64 * 1024):
                    inicio = inicio or bloque[:3]
                    total += len(bloque)
                    if total > MAX_BYTES_IMAGEN:
                        break
    except requests.RequestException as e:
        raise InstagramError(f"No se pudo descargar la imagen ({type(e).__name__}).") from None
    if estado != 200:
        raise InstagramError(f"La URL de la imagen respondió HTTP {estado}; debe ser pública.")
    if inicio != b"\xff\xd8\xff":
        raise InstagramError(f"Instagram solo acepta JPEG; la URL devolvió {tipo or 'un tipo desconocido'}.")
    if total > MAX_BYTES_IMAGEN:
        raise InstagramError("La imagen pesa más de 8 MB.")


class Instagram:
    def __init__(self, token, version=VERSION_POR_DEFECTO, dormir=time.sleep):
        self._token = token
        self._base = f"{HOST}/{version}"
        self._dormir = dormir

    def _llamar(self, metodo, ruta, **campos):
        campos = {k: v for k, v in campos.items() if v is not None}
        campos["access_token"] = self._token
        envio = {"params": campos} if metodo == "GET" else {"data": campos}
        try:
            r = requests.request(metodo, f"{self._base}/{ruta}", timeout=60, **envio)
        except requests.RequestException as e:
            # El mensaje original puede incluir la URL con el token: no se propaga.
            raise InstagramError(f"Falló la conexión con Instagram en {ruta} ({type(e).__name__}).") from None
        try:
            cuerpo = r.json()
        except ValueError:
            raise InstagramError(f"Instagram respondió HTTP {r.status_code} sin JSON en {ruta}.") from None
        if not r.ok or "error" in cuerpo:
            error = cuerpo.get("error", {})
            mensaje = error.get("error_user_msg") or error.get("message") or "error desconocido"
            raise InstagramError(
                f"Instagram rechazó {ruta}: {mensaje} "
                f"(HTTP {r.status_code}, código {error.get('code')}, subcódigo {error.get('error_subcode')})"
            )
        return cuerpo

    def cuenta(self):
        """Devuelve id y username de la única cuenta de Instagram asignada al token."""
        cuentas = self._llamar("GET", "me/assigned_instagram_accounts", fields="id,username").get("data", [])
        if len(cuentas) != 1:
            nombres = ", ".join("@" + c["username"] for c in cuentas) or "ninguna"
            raise InstagramError(f"El token debe tener exactamente una cuenta de Instagram; tiene: {nombres}.")
        return cuentas[0]

    def crear_contenedor(self, user_id, image_url, caption, alt_text=None):
        return self._llamar(
            "POST", f"{user_id}/media", image_url=image_url, caption=caption, alt_text=alt_text
        )["id"]

    def esperar_contenedor(self, contenedor_id):
        for espera in ESPERAS_SEGUNDOS:
            self._dormir(espera)
            estado = self._llamar("GET", contenedor_id, fields="status_code,status")
            codigo = estado.get("status_code")
            if codigo == "FINISHED":
                return
            if codigo != "IN_PROGRESS":
                raise InstagramError(f"El contenedor quedó en {codigo}: {estado.get('status', 'sin detalle')}")
        raise InstagramError("Instagram no terminó de procesar la imagen en 5 minutos. No se publicó nada.")

    def publicar_contenedor(self, user_id, contenedor_id):
        """Publica. No se reintenta: si se corta la conexión, el post pudo haber salido."""
        try:
            return self._llamar("POST", f"{user_id}/media_publish", creation_id=contenedor_id)["id"]
        except InstagramError as e:
            raise InstagramError(f"{e} Revisa el perfil antes de reintentar: podría haberse publicado.") from None

    def publicar_imagen(self, user_id, image_url, caption, alt_text=None):
        """Flujo completo de una imagen suelta. Devuelve el ID del post."""
        contenedor = self.crear_contenedor(user_id, image_url, caption, alt_text)
        self.esperar_contenedor(contenedor)
        return self.publicar_contenedor(user_id, contenedor)

    def publicar_carrusel(self, user_id, image_urls, caption):
        """Crea un contenedor por imagen, los agrupa en un carrusel y lo publica."""
        if not 2 <= len(image_urls) <= MAX_ITEMS_CARRUSEL:
            raise InstagramError(f"Un carrusel lleva de 2 a {MAX_ITEMS_CARRUSEL} imágenes; llegaron {len(image_urls)}.")
        hijos = [
            self._llamar("POST", f"{user_id}/media", image_url=url, is_carousel_item="true")["id"]
            for url in image_urls
        ]
        for hijo in hijos:
            self.esperar_contenedor(hijo)
        carrusel = self._llamar(
            "POST", f"{user_id}/media", media_type="CAROUSEL", children=",".join(hijos), caption=caption
        )["id"]
        self.esperar_contenedor(carrusel)
        return self.publicar_contenedor(user_id, carrusel)

    def permalink(self, media_id):
        return self._llamar("GET", media_id, fields="permalink")["permalink"]

    def metricas(self, media_id):
        """Métricas acumuladas del post. Una métrica que Instagram no devuelve queda fuera (no es 0)."""
        datos = self._llamar("GET", f"{media_id}/insights", metric=",".join(METRICAS_POST)).get("data", [])
        resultado = {}
        for m in datos:
            valores = m.get("values") or []
            valor = valores[0].get("value") if valores else (m.get("total_value") or {}).get("value")
            if isinstance(valor, (int, float)):
                resultado[m["name"]] = valor
        return resultado

    def resumen_cuenta(self, user_id):
        return self._llamar("GET", user_id, fields="followers_count,follows_count,media_count")
