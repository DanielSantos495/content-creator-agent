"""Base de demostración para ver el panel con datos antes de que la cuenta tenga historia.

Crea datos/demo.db y datos/demo-salida/ (nunca toca datos/agente.db). Las métricas son SIMULADAS: el panel
lo avisa con una franja mientras corre en modo demo.
"""

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from agente.db import Base, iso
from creador.diseno import elegir_diseno
from creador.guion import EJEMPLOS, cargar_nicho
from creador.modelos import Diseno, Guion

DEMO_GUIONES = Path(__file__).parent / "demo_guiones"
# Guion de ejemplo -> (pilar, voz). Los temas salen de la portada de cada guion.
CATALOGO = {
    "cola-perro": ("comportamiento y lenguaje corporal", "base"),
    "gato-aburrido": ("juego y enriquecimiento en casa", "base"),
    "gato-caja": ("curiosidades de perros y gatos", "peludo"),
    "perro-bostezo": ("comportamiento y lenguaje corporal", "base"),
    "arenera": ("orden y accesorios del hogar con mascotas", "base"),
    "unas": ("cuidado diario y bienestar", "base"),
    "tumbar": ("curiosidades de perros y gatos", "peludo"),
    "comida": ("orden y accesorios del hogar con mascotas", "base"),
}
# Efecto simulado por pilar sobre la tasa de guardados + compartidos, para que los cortes tengan algo que mostrar.
EFECTO_PILAR = {
    "juego y enriquecimiento en casa": 1.45,
    "comportamiento y lenguaje corporal": 1.2,
    "cuidado diario y bienestar": 1.0,
    "curiosidades de perros y gatos": 0.85,
    "orden y accesorios del hogar con mascotas": 0.7,
}
MOTIVOS = ["muy técnico para la audiencia", "el gancho promete más de lo que da", "tema repetido de la semana pasada"]


def _renders(nicho, carpeta, render):
    """Renderiza cada guion de ejemplo con dos diseños. Devuelve [{guion, carpeta, tema, pilar, voz}]."""
    salida = []
    rutas = sorted(EJEMPLOS.glob("*.json")) + sorted(DEMO_GUIONES.glob("*.json"))
    for ruta in rutas:
        pilar, voz = CATALOGO[ruta.stem]
        for j in range(2):
            guion = Guion.model_validate_json(ruta.read_text(encoding="utf-8"))
            guion.diseno = Diseno(**elegir_diseno(nicho["estilo_visual"], semilla=f"{ruta.stem}-{j}"))
            destino = carpeta / f"{ruta.stem}-{j}"
            destino.mkdir(parents=True, exist_ok=True)
            if render and not list(destino.glob("slide-*.jpg")):
                render(guion, nicho, destino)
            salida.append({"guion": guion, "carpeta": destino, "tema": guion.slides[0].titulo, "pilar": pilar, "voz": voz})
    return salida


def _revision(azar, aprobado=True):
    criterios = [
        {"nombre": n, "puntaje": azar.choice([4, 5, 5]) if aprobado else azar.choice([2, 3, 4]), "comentario": "Bien."}
        for n in ("veracidad", "tono", "gancho", "legibilidad", "riesgos")
    ]
    datos = [{"afirmacion": "Dato de comportamiento", "veredicto": "confirmado" if aprobado or azar.random() < .5 else "dudoso",
              "fuente": "https://www.aspca.org/"} for _ in range(azar.randint(1, 3))]
    return {"criterios": criterios, "datos": datos, "correcciones": [] if aprobado else ["Quita la afirmación sin fuente."]}


def crear(ruta_db, nicho_ruta, carpeta, render=None, semilla=7):
    azar = random.Random(semilla)
    ruta_db = Path(ruta_db)
    if ruta_db.exists():
        ruta_db.unlink()
    db = Base(ruta_db)
    nicho = cargar_nicho(nicho_ruta)
    nombre = Path(nicho_ruta).stem
    renders = _renders(nicho, Path(carpeta), render)
    ahora = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    for dia in range(64, -1, -1):
        fecha = ahora - timedelta(days=dia)
        for agente, base_tokens in (("investigador", 60000), ("estratega", 9000), ("creador", 26000), ("revisor", 38000)):
            entrada = int(base_tokens * azar.uniform(.7, 1.3))
            db.con.execute(
                "INSERT INTO uso (fecha, agente, entrada, salida, busquedas) VALUES (?, ?, ?, ?, ?)",
                (iso(fecha.replace(hour=11)), agente, entrada, entrada // 6, azar.randint(4, 14) if agente in ("investigador", "revisor") else 0),
            )
        for k in range(azar.randint(1, 3)):
            db.con.execute(
                "INSERT OR IGNORE INTO signals (nicho, fuente, tema, resumen, url, evidencia, pilar, usada, creado) VALUES (?,?,?,?,?,?,?,?,?)",
                (nombre, azar.choice(["reddit", "reddit", "web", "noticias"]), "Señal", "Resumen", f"https://example.org/{dia}-{k}",
                 "120 comentarios", azar.choice(list(EFECTO_PILAR)), int(azar.random() < .4), iso(fecha.replace(hour=11))),
            )
    db.con.commit()

    def nuevo_post(r, creado, estado, **extra):
        guion = r["guion"]
        brief = {"tema": r["tema"], "pilar": r["pilar"], "formato": guion.formato, "gancho": r["tema"][:50], "angulo": "", "voz": r["voz"]}
        post_id = db.crear_post(nombre, brief)
        aprobado = not extra.get("motivo_rechazo", "").startswith("Revisor")
        campos = {"estado": estado, "guion": guion.model_dump(), "revision": _revision(azar, aprobado), "carpeta": str(r["carpeta"]), **extra}
        db.actualizar(post_id, **campos)
        db.con.execute("UPDATE posts SET creado = ?, actualizado = ? WHERE id = ?", (iso(creado), iso(creado), post_id))
        db.con.commit()
        return post_id

    # Publicados en los últimos 60 días, uno al día casi siempre, a las 18:00 o 12:00 de Colombia (UTC-5).
    for dia in range(60, 0, -1):
        if azar.random() < .15:
            continue
        r = azar.choice(renders)
        formato, pilar, voz = r["guion"].formato, r["pilar"], r["voz"]
        hora_local = azar.choice([18, 18, 18, 12, 20])
        publicado = (ahora - timedelta(days=dia)).replace(hour=(hora_local + 5) % 24)
        post_id = nuevo_post(r, publicado - timedelta(hours=12), "publicado",
                             publicado=iso(publicado), programado_para=iso(publicado), editado=int(azar.random() < .22),
                             permalink=f"https://www.instagram.com/p/demo{dia}/", ig_media_id=f"demo{dia}")
        crecimiento = 1 + (60 - dia) * 0.018
        alcance = int(azar.uniform(600, 1400) * crecimiento * (1.25 if formato == "carrusel" else .9) * (1.1 if hora_local == 18 else .9))
        tasa = azar.uniform(.018, .042) * EFECTO_PILAR[pilar] * (1.15 if voz == "peludo" else 1)
        guardados = int(alcance * tasa * .65)
        compartidos = int(alcance * tasa * .35)
        for horas, parte in ((24, .55), (72, .85), (168, 1.0)):
            if publicado + timedelta(hours=horas) > ahora:
                continue
            datos = {"reach": int(alcance * parte), "saved": int(guardados * parte), "shares": int(compartidos * parte),
                     "likes": int(alcance * parte * azar.uniform(.04, .08)), "comments": int(alcance * parte * .006),
                     "views": int(alcance * parte * 1.7), "follows": int(alcance * parte * .004)}
            db.con.execute("INSERT INTO metrics (post_id, horas_desde_publicacion, datos, creado) VALUES (?, ?, ?, ?)",
                           (post_id, horas, json.dumps(datos), iso(publicado + timedelta(hours=horas))))
        db.con.commit()

    # Descartados por el Revisor y por el dueño.
    for _ in range(5):
        nuevo_post(azar.choice(renders), ahora - timedelta(days=azar.randint(2, 28)), "descartado",
                   motivo_rechazo="Revisor: veracidad (3/5): dato sin fuente veterinaria")
    for motivo in MOTIVOS:
        nuevo_post(azar.choice(renders), ahora - timedelta(days=azar.randint(2, 28)), "descartado", motivo_rechazo=f"Daniel: {motivo}")

    # Programados para los próximos días y dos esperando aprobación.
    for dia, indice in ((1, 2), (2, 9), (3, 13), (5, 6)):
        cuando = (ahora + timedelta(days=dia)).replace(hour=23)  # 18:00 en Colombia
        nuevo_post(renders[indice], ahora - timedelta(hours=3), "aprobado", programado_para=iso(cuando))
    for indice in (11, 0):
        nuevo_post(renders[indice], ahora - timedelta(hours=1), "revisado")

    # Seguidores por día (tabla cuenta del Analista, Fase 4).
    db.con.execute("CREATE TABLE IF NOT EXISTS cuenta (id INTEGER PRIMARY KEY, nicho TEXT NOT NULL, fecha TEXT NOT NULL,"
                   " seguidores INTEGER, publicaciones INTEGER, datos TEXT)")
    seguidores = 1040
    for dia in range(64, -1, -1):
        seguidores += azar.randint(-2, 7) + (64 - dia) // 12
        db.con.execute("INSERT INTO cuenta (nicho, fecha, seguidores, publicaciones, datos) VALUES (?, ?, ?, ?, '{}')",
                       (nombre, iso(ahora - timedelta(days=dia)), seguidores, 20 + (64 - dia)))

    db.con.executemany("INSERT INTO hypotheses (nicho, enunciado, variable, estado, evidencia, creado) VALUES (?,?,?,?,?,?)", [
        (nombre, "Los posts de juego en casa se guardan más que los de orden del hogar", "pilar", "abierta", "8 vs 5 posts", iso(ahora)),
        (nombre, "Publicar a las 18:00 da más alcance que a las 12:00", "hora", "abierta", None, iso(ahora)),
    ])
    db.con.execute("INSERT INTO learnings (nicho, texto, vigente, creado) VALUES (?,?,1,?)",
                   (nombre, "Los carruseles con pasos concretos superan a los de curiosidades en guardados.", iso(ahora)))
    db.con.commit()
    db.con.close()
    return ruta_db
