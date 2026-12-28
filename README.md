# Content Creator Agent

Agente que crea y publica contenido en Instagram. Esta es la Fase 0: un script que publica una imagen por la API oficial.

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

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```
