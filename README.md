# Content Creator Agent

Agente que crea y publica contenido en Instagram. Esta es la Fase 0: un script que publica una imagen por la API oficial.

## 1. Preparar la cuenta y el token (una sola vez)

1. En la app de Instagram, pasa la cuenta a **Professional** (Business o Creator) y déjala pública.
2. Con tu sesión de Facebook abierta, [regístrate como desarrollador de Meta](https://developers.facebook.com/async/registration). Pide verificar teléfono y correo.
3. [Crea una app](https://developers.facebook.com/apps/creation/) con el caso de uso **Other** y el tipo **Business**.
4. En la app, busca el producto **Instagram** y pulsa **Set up**.
5. En **Instagram > API setup with Instagram login**, agrega la cuenta e inicia sesión con ella.
6. Pulsa **Generate token** junto a la cuenta y cópialo. Necesita los permisos `instagram_business_basic` e `instagram_business_content_publish`.

El token dura 60 días. Meta cambia a veces los nombres de los menús.

## 2. Instalar

```bash
python3 -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env         # pega el token en .env
```

El `.env` está en `.gitignore`. No pegues el token en el código, en issues ni en chats.

## 3. Publicar

Primero revisa el token y la imagen sin publicar:

```bash
python -m publicador --verificar \
  --imagen https://raw.githubusercontent.com/DanielSantos495/content-creator-agent/main/assets/prueba.jpg \
  --caption "Más ventas sin más tráfico."
```

Quita `--verificar` para publicar. El script imprime el enlace del post.

La imagen debe ser un JPEG de máximo 8 MB, con proporción entre 4:5 y 1.91:1, en una URL pública.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```
