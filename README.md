# Content Creator Agent

Agente que crea y publica contenido en Instagram.

- **Fase 0, `publicador/`:** publica una imagen por la API oficial (secciones 1 a 3).
- **Fase 1, `creador/` y `visual/`:** convierte un tema en un carrusel o una imagen suelta, listo para revisar (sección 4).
- **Fases 2 y 3, `agente/`:** Investigador, Estratega, Revisor, cola de aprobación y publicación diaria (secciones 5 y 9).
- **Fase 4, `agente/analista.py`:** métricas, motor de decisión (bandit) y aprendizajes (sección 6).
- **Fase 5, `agente/alertas.py`:** alertas por Telegram y guardrails (sección 7).
- **Panel, `panel/`:** página para aprobar, programar, medir y editar el nicho (sección 8).

## 1. Preparar la cuenta y el token (una sola vez)

1. En la app de Instagram, pasa la cuenta a **Professional** (Business o Creator) y déjala pública.
2. Con tu sesión de Facebook abierta, [regístrate como desarrollador de Meta](https://developers.facebook.com/async/registration). Pide verificar teléfono y correo.
3. [Crea una app](https://developers.facebook.com/apps/creation/) con el caso de uso **Manage messaging & content on Instagram** y asóciala a un portafolio comercial. Sin portafolio no aparece la opción del paso 4.
4. En la app, abre **Use cases > Manage messaging & content on Instagram > Customize > API setup with Unified login** y, en la sección 1, pulsa **Crear nueva configuración** con los valores que trae.
5. En **Generate access tokens**, pulsa **Add account** e invita a tu cuenta como Instagram Tester. Acepta la invitación en instagram.com: **Settings > Website permissions > Apps and websites > Tester Invites**.
6. Pulsa **Generate token** y cópialo: solo se muestra una vez. Necesita los permisos `instagram_basic`, `instagram_content_publish` e `instagram_manage_insights` (este último para medir resultados en la Fase 4).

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

## 5. Pipeline diario (Fases 2 y 3)

Cada día el agente investiga, elige el tema, escribe, revisa y deja el post en una cola. **Nada se publica sin tu aprobación.**

1. **Investigador:** busca en la web y en Reddit (por búsqueda web, porque Reddit ya no da acceso nuevo a su API) y en los feeds RSS de `fuentes.rss` del nicho. Guarda de 20 a 30 señales, cada una con su URL.
2. **Estratega:** elige el tema y el formato (carrusel o imagen suelta), sin repetir lo reciente y teniendo en cuenta los motivos con que rechazaste posts antes.
3. **Creador:** escribe el guion.
4. **Revisor:** lo califica de 1 a 5 en veracidad, tono, gancho, legibilidad y riesgos, y verifica los datos en la web. Si algo queda por debajo de 4 o un dato es dudoso, el Creador lo reescribe con esas correcciones (hasta 2 veces). Si sigue mal, se descarta y se prepara otro.
5. **Cola:** el post aprobado por el Revisor queda en `salida/post-<id>/` esperando tu decisión.

```bash
python -m agente diario                  # prepara los posts del día (según "frecuencia" del nicho)
python -m agente cola                    # lo que espera tu aprobación
python -m agente ver 4                   # guion, caption y notas del Revisor
python -m agente aprobar 4               # sale en la próxima publicación
python -m agente aprobar 4 --para "2026-12-30 18:00"
python -m agente rechazar 4 --motivo "muy técnico"   # el Estratega lo tendrá en cuenta
python -m agente rehacer 4               # después de editar salida/post-4/guion.json
python -m agente publicar                # publica lo aprobado cuya hora llegó
python -m agente estado                  # pausa, tokens del día y % publicado sin editar
```

Si editas el `guion.json`, corre `rehacer` antes de aprobar: así se regeneran las imágenes y el post cuenta como editado en la métrica de la Fase 3 (meta: más del 70% publicado sin cambios).

**Interruptor de emergencia:** `python -m agente pausa` detiene toda publicación al instante, también la que ya está en curso entre un post y otro. `python -m agente reanudar` la vuelve a activar.

**Límites:** `PRESUPUESTO_TOKENS_DIA` frena las llamadas a Claude al llegar al tope y `MAX_POSTS_DIA` limita lo que se publica en un día. Si una publicación se corta a mitad, el post queda en `revisar_manual` y no se reintenta solo: mira el perfil antes de volver a aprobarlo.

### Imágenes públicas (Cloudflare R2)

Instagram descarga las imágenes desde una URL pública. Crea un bucket en R2, activa su acceso público (dominio r2.dev o uno propio), crea un token de API con permiso de escritura en ese bucket y llena las variables `R2_*` de tu `.env`. Compruébalo sin publicar nada con `python -m agente probar-r2`.

### Correrlo solo cada día

Con cron, en hora de Colombia (`crontab -e`):

```
0 6 * * *  cd /ruta/content-creator-agent && .venv/bin/python -m agente diario   >> datos/diario.log 2>&1
0 18 * * * cd /ruta/content-creator-agent && .venv/bin/python -m agente publicar >> datos/publicar.log 2>&1
```

Entre las 6:00 y las 18:00 revisas la cola y apruebas.

Para la Fase 4 agrega también:

```
0 7 * * *  cd /ruta/content-creator-agent && .venv/bin/python -m agente medir    >> datos/medir.log 2>&1
0 8 * * 1  cd /ruta/content-creator-agent && .venv/bin/python -m agente aprender >> datos/aprender.log 2>&1
```

Y las alertas (sección 7) después de preparar y de publicar:

```
30 6 * * *  cd /ruta/content-creator-agent && .venv/bin/python -m agente alertas >> datos/alertas.log 2>&1
30 18 * * * cd /ruta/content-creator-agent && .venv/bin/python -m agente alertas >> datos/alertas.log 2>&1
```

## 6. Ciclo de aprendizaje (Fase 4)

1. **Medir** (`python -m agente medir`, a diario): guarda las métricas de cada post publicado a las 24, 72 y 168 horas (alcance, guardados, compartidos, likes, comentarios, vistas, seguidores ganados) y los seguidores de la cuenta. Necesita el permiso `instagram_manage_insights` en el token: si lo generaste solo con `instagram_basic` e `instagram_content_publish`, vuelve a generarlo con ese permiso agregado.
2. **Score:** `(guardados + 2 × compartidos) / alcance`, siempre a las 72 horas para comparar posts de la misma edad.
3. **Motor de decisión:** antes de planear, un bandit (Thompson sampling) elige el pilar y el tipo de gancho de cada post según qué combinaciones superaron la mediana del score, con un 20% de exploración. El Estratega elige el tema concreto dentro de eso con las señales del día.
4. **Aprender** (`python -m agente aprender`, semanal): el Analista resume qué funciona en frases con su evidencia, confirma o descarta hipótesis (mínimo 6 posts que la prueben) y propone hasta dos nuevas. El Estratega lee los aprendizajes y las hipótesis abiertas cada día.

`python -m agente resultados` muestra el score de los últimos posts, el estado del bandit y los aprendizajes vigentes.

## 7. Alertas

`python -m agente alertas` revisa la salud del agente y avisa de:

- posts que esperan tu aprobación (urgente si llevan más de 20 horas), errores repetidos y publicaciones cortadas;
- pausa activa, presupuesto de tokens por encima del 80% y días sin nada para publicar;
- token de Instagram que dejó de funcionar;
- score que bajó dos semanas seguidas (queda marcado en la base para que una futura publicación automática vuelva a pedir tu aprobación).

Cada aviso se manda una sola vez por día. Para recibirlos en el celular, crea un bot con [@BotFather](https://t.me/BotFather), escríbele un mensaje, busca tu `chat_id` en `https://api.telegram.org/bot<TOKEN>/getUpdates` y llena `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID` en `.env`. Sin esas variables, las alertas salen en pantalla.

## 8. Panel de administración

Una página local para manejar el agente sin la línea de comandos: aprobar o rechazar la cola, ver lo programado con la vista previa de cada post, medir resultados, ver lo que aporta el agente, editar el nicho (los prompts) y conectar las cuentas.

```bash
pip install -r requirements.txt
cd panel/web && npm install && npm run build && cd ../..
python -m panel            # abre http://127.0.0.1:8600 con datos/agente.db
python -m panel --demo     # con datos simulados, para verlo antes de tener historia
```

- **Hoy:** lo que espera tu aprobación (aprobar para la próxima franja de las 18:00, otra hora o rechazar con motivo), la semana y alertas.
- **Calendario:** mes o vista del perfil con lo programado arriba; cada post abre una vista previa como en Instagram (carrusel, caption cortado en 125 caracteres) con la revisión, la fuente y los resultados.
- **Resultados:** alcance, guardados, compartidos y la tasa (guardados + compartidos) / alcance, por día, por post y por pilar, formato, voz, hora y paleta. Los grupos con menos de 3 posts se marcan como insuficientes.
- **Agente:** embudo de idea a publicación, % publicado sin editar (meta 70%), puntajes del Revisor, tokens por agente, tus rechazos y lo que aprende el Analista.
- **Nicho y prompts:** edita `nichos/peludos-es.yaml` (conserva sus comentarios) y muestra el prompt de sistema exacto que recibe cada agente.
- **Conexiones:** token de Instagram, clave de Claude y R2 (se guardan en `.env`), prueba de conexión e interruptor de pausa.

En local escucha solo en 127.0.0.1 y no pide contraseña. En `--demo` la base y el nicho son copias en `datos/`.

### En la nube (Railway)

El `Dockerfile` arma el panel, el agente y el render de slides en un solo servicio:

1. Servicio desde este repo, con un volumen montado en `/data` (base, nicho editado y slides).
2. Variables del servicio: `PANEL_CLAVE` (contraseña del panel, mínimo 12 caracteres), `ANTHROPIC_API_KEY`, `IG_ACCESS_TOKEN`, las `R2_*` y, si quieres, `TELEGRAM_*`, `PRESUPUESTO_TOKENS_DIA` y `MAX_POSTS_DIA`. Nunca en el repo.
3. Dominio público de Railway (HTTPS). Healthcheck: `/api/salud`.

Sin `PANEL_CLAVE` el panel se niega a arrancar fuera de 127.0.0.1. La sesión es una cookie firmada (HttpOnly, Secure, SameSite=Strict) que dura 14 días; cambiar la contraseña cierra todas las sesiones. Tras 5 intentos fallidos desde una IP el ingreso se bloquea 15 minutos.

**Agenda automática** (en Conexiones, arranca apagada): reemplaza al cron en la nube y corre, en hora de Colombia, `diario` a las 6:00, `alertas` a las 6:45 y 18:30, `medir` a las 7:00, `aprender` los lunes a las 8:00 y `publicar` a las 18:00. Publicar solo saca lo que aprobaste y respeta la pausa. Cada tarea se puede correr a mano y muestra su última salida. En la nube las claves no se editan desde el panel: se cambian en Railway > Variables.

## 9. Evals

Prueban cada agente con llamadas reales, así que cuestan dinero y piden confirmación:

```bash
python -m evals revisor --confirmo-costo        # debe rechazar los casos malos de evals/casos/revisor/ y aprobar los buenos
python -m evals creador --confirmo-costo        # 10 temas; meta: 70% aprobados por el Revisor
python -m evals investigador --confirmo-costo   # meta: 20 señales con fuente
```

El detalle queda en `evals/resultados/` para comparar antes y después de cambiar un prompt.

**Sin gastar API:** `python -m evals.chat exportar revisor` (o `creador`, `estratega`, `investigador`, `analista`) crea en `evals/chat/` un archivo por caso con el prompt exacto. Se responde en un chat con Claude, la respuesta se guarda como `<caso>.json` y `python -m evals.chat calificar evals/chat/<carpeta>` la califica con las mismas reglas del pipeline. Sirve para iterar prompts; el modelo del chat puede no ser el mismo del pipeline, así que lo pulido se confirma al final con la eval por API.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```
