# Content Creator Agent

Agente que crea y publica contenido en Instagram.

- **Fase 0, `publicador/`:** publica una imagen por la API oficial (secciones 1 a 3).
- **Fase 1, `creador/` y `visual/`:** convierte un tema en un carrusel listo para revisar (sección 4).

## 1. Preparar la cuenta y el token (una sola vez)

1. En la app de Instagram, pasa la cuenta a **Professional** (Business o Creator) y déjala pública.
2. Con tu sesión de Facebook abierta, [regístrate como desarrollador de Meta](https://developers.facebook.com/async/registration). Pide verificar teléfono y correo.
3. [Crea una app](https://developers.facebook.com/apps/creation/) con el caso de uso **Manage messaging & content on Instagram** y asóciala a un portafolio comercial. Sin portafolio no aparece la opción del paso 4.
4. En la app, abre **Use cases > Manage messaging & content on Instagram > Customize > API setup with Unified login** y, en la sección 1, pulsa **Crear nueva configuración** con los valores que trae.
5. En **Generate access tokens**, pulsa **Add account** e invita a tu cuenta como Instagram Tester. Acepta la invitación en instagram.com: **Settings > Website permissions > Apps and websites > Tester Invites**.
6. Pulsa **Generate token** y cópialo: solo se muestra una vez. Necesita los permisos `instagram_basic` e `instagram_content_publish`.

Ese token de usuario del sistema no caduca: trátalo como una contraseña. Meta cambia a veces los nombres de los menús.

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
  --caption "Tu peludo también se aburre. ¿A qué juegan en casa?"
```

Quita `--verificar` para publicar. El script imprime el enlace del post.

La imagen debe ser un JPEG de máximo 8 MB, con proporción entre 4:5 y 1.91:1, en una URL pública.

## 4. Crear carruseles

Necesita Node 22 o superior y una clave de la [consola de Claude](https://platform.claude.com/) con saldo. Es un servicio aparte de la suscripción de claude.ai.

```bash
pip install -r requirements.txt
cd visual && npm install && cd ..
# agrega ANTHROPIC_API_KEY a tu .env
python -m creador "Por qué tu gato amasa la cobija"
python -m creador --temas nichos/peludos-es.temas.txt    # varios temas, uno por línea
```

Cada carrusel queda en `salida/<tema>/`: los `slide-N.jpg` de 1080x1350 y un `guion.json` con el caption, los hashtags y los datos que conviene verificar antes de publicar. Si editas el `guion.json`, vuelve a generar las imágenes sin gastar tokens:

```bash
python -m creador --render salida/por-que-tu-gato-amasa-la-cobija/guion.json
```

Para ajustar el resultado:

- **Nicho:** `nichos/peludos-es.yaml` (audiencia, pilares, prohibiciones, colores, CTA).
- **Tono y calidad:** `creador/ejemplos/`, los guiones que el modelo toma como referencia.
- **Diseño:** `visual/plantilla.tsx`.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```
