"""Flujo de carrusel e imagen suelta, con las llamadas a la API grabadas."""

import pytest

from publicador import instagram
from publicador.instagram import Instagram, InstagramError


@pytest.fixture
def ig(monkeypatch):
    llamadas = []
    contador = iter(range(1, 100))

    def falso(self, metodo, ruta, **campos):
        llamadas.append((metodo, ruta, campos))
        if ruta.endswith("/media"):
            return {"id": f"c{next(contador)}"}
        if ruta.endswith("/media_publish"):
            return {"id": "m1"}
        return {"status_code": "FINISHED", "status": ""}

    monkeypatch.setattr(Instagram, "_llamar", falso)
    monkeypatch.setattr(instagram, "ESPERAS_SEGUNDOS", (0,))
    return Instagram("token"), llamadas


def test_carrusel(ig):
    cliente, llamadas = ig
    urls = [f"https://img.ejemplo.com/{i}.jpg" for i in range(3)]
    assert cliente.publicar_carrusel("17", urls, "Hola #uno") == "m1"
    creaciones = [c for _, r, c in llamadas if r == "17/media"]
    assert creaciones[:3] == [{"image_url": u, "is_carousel_item": "true"} for u in urls]
    assert creaciones[3] == {"media_type": "CAROUSEL", "children": "c1,c2,c3", "caption": "Hola #uno"}
    # Se espera a cada hijo y al carrusel antes de publicar.
    assert [r for _, r, _ in llamadas if r.startswith("c")] == ["c1", "c2", "c3", "c4"]
    assert llamadas[-1] == ("POST", "17/media_publish", {"creation_id": "c4"})


@pytest.mark.parametrize("cantidad", [1, 11])
def test_carrusel_cantidad_invalida(ig, cantidad):
    cliente, llamadas = ig
    with pytest.raises(InstagramError, match="de 2 a 10"):
        cliente.publicar_carrusel("17", ["https://a/x.jpg"] * cantidad, "c")
    assert llamadas == []


def test_imagen_suelta(ig):
    cliente, llamadas = ig
    assert cliente.publicar_imagen("17", "https://a/x.jpg", "cap", "alt") == "m1"
    assert llamadas[0][2]["alt_text"] == "alt"
    assert llamadas[-1][1] == "17/media_publish"
