"""Forma exacta del guion de un post. Es el contrato entre el LLM y la plantilla."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator


# Largo máximo (título, texto) que cabe en cada tipo de slide de la plantilla.
LIMITES = {"portada": (50, 60), "contenido": (60, 170), "cierre": (50, 120), "unico": (60, 170)}


# Deben coincidir con POSES_PERRO, POSES_GATO, COLAS y OBJETOS de visual/dibujos.tsx (lo verifica una prueba).
POSES_PERRO = ("sentado", "parado", "echado", "jugando", "durmiendo", "olfateando")
POSES_GATO = ("sentado", "parado", "echado", "estirandose", "durmiendo")
COLAS = ("arriba", "moviendo", "baja", "gancho", "esponjada")
OBJETOS = (
    "pelota", "caja", "toalla", "vara", "cama", "arenera", "comedero", "correa", "rollo", "ventana", "cobija", "premio", "placa", "reloj",
)


class Dibujo(BaseModel):
    """Lo que se dibuja en el slide: un animal en una pose y, si ayuda a entender, un objeto al lado."""

    animal: Literal["perro", "gato"] | None = Field(default=None, description="Si es null, usa el animal del post")
    pose: Literal["sentado", "parado", "echado", "jugando", "estirandose", "durmiendo", "olfateando"] | None = Field(
        default=None, description="jugando y olfateando solo existen para perro; estirandose solo para gato"
    )
    cola: Literal["arriba", "moviendo", "baja", "gancho", "esponjada"] | None = Field(
        default=None, description="Solo si la posición de la cola es parte del mensaje; se ve mejor con pose parado"
    )
    objeto: Literal[OBJETOS] | None = Field(default=None, description="Un objeto del slide, si lo hay en la lista")


class Slide(BaseModel):
    tipo: Literal["portada", "contenido", "cierre", "unico"]
    titulo: str = Field(min_length=1, max_length=60, description="Frase corta. En portada y cierre, máximo 50 caracteres")
    texto: str = Field(
        max_length=170, description="Una o dos frases. Máximo 60 caracteres en la portada, donde puede ir vacío, y 120 en el cierre"
    )
    dibujo: Dibujo | None = Field(default=None, description="Qué ilustra este slide. Elige lo que mejor explique el texto")

    @model_validator(mode="after")
    def _cabe_en_la_plantilla(self):
        titulo, texto = LIMITES[self.tipo]
        if len(self.titulo) > titulo or len(self.texto) > texto:
            raise ValueError(f"en {self.tipo} el título admite {titulo} caracteres y el texto {texto}")
        return self


class Diseno(BaseModel):
    paleta: str
    papel: Literal["liso", "rayado", "cuadriculado"]
    composicion: Literal["clasica", "invertida", "centro", "nota"]


class Guion(BaseModel):
    formato: Literal["carrusel", "post_unico"] = Field(
        default="carrusel", description="carrusel: de 5 a 8 slides. post_unico: un solo slide de tipo unico"
    )
    animal: Literal["perro", "gato", "ambos"] = Field(description="Define la ilustración de la portada")
    slides: list[Slide] = Field(min_length=1, max_length=8)
    caption: str = Field(min_length=1, max_length=1500, description="Texto del post, sin hashtags")
    hashtags: list[Annotated[str, Field(pattern=r"^#\w+$")]] = Field(min_length=3, max_length=5)
    texto_alternativo: str = Field(max_length=1000, description="Describe el carrusel para lectores de pantalla")
    datos_por_verificar: list[str] = Field(
        description="Afirmaciones sobre salud o comportamiento que una persona debe comprobar antes de publicar"
    )
    diseno: Diseno | None = Field(default=None, description="Déjalo en null: lo asigna el sistema")

    @model_validator(mode="after")
    def _sin_poses_seguidas(self):
        """Dos slides seguidos no llevan el mismo dibujo (mismo animal, pose y cola): se cambia la pose del segundo."""
        anterior = None
        for s in self.slides:
            d = s.dibujo
            animal = (d.animal if d else None) or self.animal
            if not d or not d.pose or animal == "ambos":
                anterior = None
                continue
            poses = POSES_GATO if animal == "gato" else POSES_PERRO
            if (animal, d.pose, d.cola) == anterior:
                d.pose = next(p for p in poses if p not in (d.pose, "durmiendo"))
            anterior = (animal, d.pose, d.cola)
        return self

    @model_validator(mode="after")
    def _orden_de_slides(self):
        tipos = [s.tipo for s in self.slides]
        if self.formato == "post_unico":
            if tipos != ["unico"] or not self.slides[0].texto:
                raise ValueError("un post_unico lleva exactamente un slide de tipo unico, con título y texto")
            return self
        if not 5 <= len(tipos) <= 8:
            raise ValueError("un carrusel lleva de 5 a 8 slides")
        esperado = ["portada"] + ["contenido"] * (len(tipos) - 2) + ["cierre"]
        if tipos != esperado:
            raise ValueError("los slides deben ser: una portada, los de contenido y un cierre, en ese orden")
        if any(not s.texto for s in self.slides[1:]):
            raise ValueError("solo la portada puede tener el texto vacío")
        return self
