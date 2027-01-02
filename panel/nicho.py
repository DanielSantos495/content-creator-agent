"""Leer y editar el niche pack (nichos/<nicho>.yaml) sin perder sus comentarios, y armar los prompts de cada agente."""

import io
import re
from pathlib import Path

import yaml
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.scalarstring import DoubleQuotedScalarString

from creador.diseno import COMPOSICIONES, PAPELES

HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
TEXTOS = ("audiencia", "promesa", "objetivo_futuro", "frecuencia")
LISTAS = ("pilares", "prohibido")
FUENTES = ("subreddits", "palabras_clave", "rss", "cuentas_referencia")


class NichoInvalido(ValueError):
    pass


def _yaml():
    y = YAML()
    y.preserve_quotes = True
    y.width = 4096
    y.indent(mapping=2, sequence=4, offset=2)
    return y


def leer(ruta):
    return yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))


def _texto(valor, campo, obligatorio=True):
    if not isinstance(valor, str) or (obligatorio and not valor.strip()):
        raise NichoInvalido(f"«{campo}» debe ser un texto no vacío.")
    return valor.strip()


def _lista(valor, campo, obligatorio=True):
    if not isinstance(valor, list) or not all(isinstance(v, str) for v in valor):
        raise NichoInvalido(f"«{campo}» debe ser una lista de textos.")
    limpia = [v.strip() for v in valor if v.strip()]
    if obligatorio and not limpia:
        raise NichoInvalido(f"«{campo}» necesita al menos un elemento.")
    return limpia


def _seq(valores, flujo=False):
    s = CommentedSeq(valores)
    if flujo:
        s.fa.set_flow_style()
    return s


def validar(cambios):
    """Devuelve los cambios limpios. Solo se aceptan los campos que el panel sabe editar."""
    limpio = {}
    for campo in TEXTOS:
        if campo in cambios:
            limpio[campo] = _texto(cambios[campo], campo)
    for campo in LISTAS:
        if campo in cambios:
            limpio[campo] = _lista(cambios[campo], campo)
    if "fuentes" in cambios:
        limpio["fuentes"] = {k: _lista(v, f"fuentes.{k}", obligatorio=False) for k, v in cambios["fuentes"].items() if k in FUENTES}
        for url in limpio["fuentes"].get("rss", []):
            if not url.startswith(("http://", "https://")):
                raise NichoInvalido(f"El feed RSS «{url}» debe ser una URL http(s).")
    for grupo, claves in (("tono", ("base", "peludo_habla")), ("cta", ("principal", "secundario"))):
        if grupo in cambios:
            limpio[grupo] = {k: _texto(v, f"{grupo}.{k}") for k, v in cambios[grupo].items() if k in claves}
    if "estilo_visual" in cambios:
        e = cambios["estilo_visual"]
        estilo = {}
        if "paletas" in e:
            if not e["paletas"]:
                raise NichoInvalido("Debe quedar al menos una paleta.")
            estilo["paletas"] = {}
            for nombre, colores in e["paletas"].items():
                if not re.fullmatch(r"[a-z0-9_-]+", nombre):
                    raise NichoInvalido(f"El nombre de paleta «{nombre}» solo admite minúsculas, números, - y _.")
                for clave in ("papel", "acento", "marcador"):
                    if not HEX.match(str(colores.get(clave, ""))):
                        raise NichoInvalido(f"Paleta {nombre}: «{clave}» debe ser un color como #A1B2C3.")
                estilo["paletas"][nombre] = {k: colores[k].upper() for k in ("papel", "acento", "marcador")}
        for clave, permitidos in (("papeles", PAPELES), ("composiciones", COMPOSICIONES)):
            if clave in e:
                valores = _lista(e[clave], f"estilo_visual.{clave}")
                fuera = set(valores) - set(permitidos)
                if fuera:
                    raise NichoInvalido(f"«{', '.join(sorted(fuera))}» no existe en la plantilla. Opciones: {', '.join(permitidos)}.")
                estilo[clave] = valores
        limpio["estilo_visual"] = estilo
    return limpio


def guardar(ruta, cambios):
    """Aplica los cambios validados sobre el YAML conservando comentarios y orden. Devuelve el nicho nuevo."""
    limpio = validar(cambios)
    y = _yaml()
    doc = y.load(Path(ruta).read_text(encoding="utf-8"))
    for campo in TEXTOS:
        if campo in limpio:
            doc[campo] = limpio[campo]
    for campo in LISTAS:
        if campo in limpio:
            doc[campo] = _seq(limpio[campo])
    if "fuentes" in limpio:
        doc.setdefault("fuentes", CommentedMap())
        for k, v in limpio["fuentes"].items():
            doc["fuentes"][k] = _seq(v, flujo=True)
    for grupo in ("tono", "cta"):
        for k, v in limpio.get(grupo, {}).items():
            doc.setdefault(grupo, CommentedMap())[k] = v
    estilo = limpio.get("estilo_visual", {})
    if "paletas" in estilo:
        paletas = CommentedMap()
        for nombre, colores in estilo["paletas"].items():
            m = CommentedMap({k: DoubleQuotedScalarString(v) for k, v in colores.items()})
            m.fa.set_flow_style()
            paletas[nombre] = m
        doc["estilo_visual"]["paletas"] = paletas
    for clave in ("papeles", "composiciones"):
        if clave in estilo:
            doc["estilo_visual"][clave] = _seq(estilo[clave], flujo=True)
    buffer = io.StringIO()
    y.dump(doc, buffer)
    texto = buffer.getvalue()
    yaml.safe_load(texto)  # nunca dejar un YAML que el agente no pueda leer
    Path(ruta).write_text(texto, encoding="utf-8")
    return leer(ruta)


def prompts(nicho):
    """El prompt de sistema que recibe cada agente con este nicho, tal como lo arma su código."""
    from agente import estratega, investigador, revisor
    from creador import guion

    volcado = yaml.safe_dump(nicho, allow_unicode=True, sort_keys=False)

    def armar(modulo, **extra):
        if hasattr(modulo, "sistema"):
            try:
                return modulo.sistema(nicho, **extra) if extra else modulo.sistema(nicho)
            except TypeError:
                pass
        return modulo.INSTRUCCIONES.format(nicho=volcado, **extra)

    agentes = [
        {"agente": "investigador", "nombre": "Investigador", "hace": "Busca en la web, Reddit y RSS de 20 a 30 temas con tracción.",
         "prompt": armar(investigador, minimo=20, maximo=30)},
        {"agente": "estratega", "nombre": "Estratega", "hace": "Elige tema, formato, gancho y voz del día sin repetir lo reciente.",
         "prompt": armar(estratega)},
        {"agente": "creador", "nombre": "Creador", "hace": "Escribe el guion: slides, dibujo de cada slide, caption y hashtags.",
         "prompt": guion.construir_sistema(nicho)},
        {"agente": "revisor", "nombre": "Revisor", "hace": "Califica de 1 a 5 y verifica los datos en la web antes de la cola.",
         "prompt": armar(revisor)},
    ]
    try:  # el Analista llega con la Fase 4
        from agente import analista

        agentes.append({"agente": "analista", "nombre": "Analista", "hace": "Mide los posts publicados y propone hipótesis para decidir.",
                        "prompt": armar(analista)})
    except Exception:
        pass
    return agentes
