"""Variación visual por post dentro de la línea gráfica del nicho (paleta, papel y composición)."""

import random

PAPELES = ("liso", "rayado", "cuadriculado")
COMPOSICIONES = ("clasica", "invertida", "centro", "nota")


def elegir_diseno(estilo, anterior=None, semilla=None):
    """Escoge paleta, papel y composición al azar, sin repetir ninguna de las tres del post anterior."""
    azar = random.Random(semilla)
    anterior = anterior or {}
    opciones = {
        "paleta": list(estilo["paletas"]),
        "papel": list(estilo.get("papeles", PAPELES)),
        "composicion": list(estilo.get("composiciones", COMPOSICIONES)),
    }
    diseno = {}
    for clave, valores in opciones.items():
        libres = [v for v in valores if v != anterior.get(clave)] or valores
        diseno[clave] = azar.choice(libres)
    return diseno


def estilo_para_render(estilo, diseno):
    """Lo que necesita la plantilla: [papel, tinta, acento, marcador], tipo de papel y composición."""
    p = estilo["paletas"][diseno["paleta"]]
    return {
        "paleta": [p["papel"], estilo["tinta"], p["acento"], p["marcador"]],
        "papel": diseno["papel"],
        "composicion": diseno["composicion"],
    }
