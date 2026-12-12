# Publicación de CageInfo y Google

## Estado

Preparación local para Render con cuentas persistentes. Todavía falta crear la cuenta de alojamiento, aprobar su coste, desplegar y verificar la dirección pública. No se ha enviado la web a Google.

## Publicar con las cuentas actuales

El servicio se llama `ufcinfo`. Si ya se creó como `octagon`, renombrar primero ese servicio existente en Render antes de sincronizar este Blueprint: Render identifica los recursos por su nombre y un nombre nuevo puede crear otro servicio. Conservar el disco de cuentas existente.

1. Crear una cuenta en https://dashboard.render.com/ y conectar GitHub.
2. Crear un Blueprint y elegir `bc-builds/CAGEinfo`, rama `main`. Usa el archivo `render.yaml` del repositorio.
3. Revisar el importe antes de crear el servicio: el archivo solicita Starter y un disco persistente de 1 GB. Consultar https://render.com/pricing. No usar un disco temporal para SQLite.
4. Confirmar la creación cuando se haya aceptado el presupuesto. Esperar a que el servicio esté disponible y copiar su dirección HTTPS.
5. Abrir la dirección y `/api/health`. Probar registro, inicio de sesión y recuperación del seguimiento desde otro navegador. Comprobar que las cuentas se conservan después de un despliegue.

Render proporciona `RENDER_EXTERNAL_URL`. El servidor usa ese origen para las cookies, el enlace canónico, `robots.txt` y `sitemap.xml`. Si se conecta un dominio propio, establecer `OCTAGON_PUBLIC_ORIGIN` con el origen HTTPS exacto y volver a desplegar. Las cuentas locales no se trasladan automáticamente a Render.

## Solicitar indexación

1. Abrir https://search.google.com/search-console y añadir una propiedad de prefijo de URL con la dirección HTTPS publicada.
2. Elegir verificación mediante etiqueta HTML. Copiar solamente el valor de `content` a la variable de entorno `GOOGLE_SITE_VERIFICATION` en Render. Volver a desplegar y completar la verificación en Search Console.
3. En Sitemaps, enviar `sitemap.xml`.
4. En Inspección de URLs, comprobar la página de inicio y solicitar indexación.

El servidor incluye la verificación en el HTML, sin depender de JavaScript. El mapa (`sitemap.xml`) lista la portada, la privacidad y cada página propia: `/luchadores/<nombre>`, `/carteleras/<velada>` y `/rankings/<división>`. Rumores permanece incompleta y su automatización no se activa al publicar.

**Qué ve Google en cada página.** El servidor responde cada dirección propia con su título, descripción, foto y enlace canónico (`assets/data/share-index.json`, generado por `scripts/build-share-index.mjs`). Las fichas y carteleras llevan además datos estructurados `application/ld+json` de schema.org: `Person` para un luchador (nombre, apodo, lugar de nacimiento, altura, gimnasio y su ficha oficial de UFC en `sameAs`) y `SportsEvent` para una velada (fecha, lugar, organizador y los luchadores del combate estelar si ya están anunciados). Las veladas con el combate estelar sin anunciar se titulan con su fecha y no con «TBD vs. TBD». Dentro de la web, los nombres de luchadores y los botones de cartelera son enlaces reales (`<a href="/luchadores/…">`), para que el buscador pueda pasar de una página a otra; un clic normal abre la ficha sin recargar y Ctrl/⌘ + clic la abre en otra pestaña. Lo comprueban `tests/test_accounts.py` (`test_shared_pages_describe_themselves_to_search_engines`) y `tests/test-fighter-directory.mjs`. Para ver si Google ya trae visitas: Search Console (Rendimiento) y el panel de administrador, pestaña Visitas, «De dónde llegan».

## Dominio propio con página «Muy pronto»

`cageinfo.com` tiene su propio servicio en Render, separado de la web en la que se trabaja:

- **`cageinfo`** (Static Site, gratis): solo la página «Muy pronto» (`coming-soon.html`). Se construye con `python3 scripts/build-coming-soon.py`, que genera `coming-soon-site/` con la página y solo los archivos que usa (favicon y fuentes). No enlaza a la web actual. Variable de Environment: `LAUNCH_AT` (opcional, fecha de estreno como `2027-02-01 20:00`, hora de España; con ella aparece la cuenta atrás). Cada cambio en `main` la vuelve a publicar.
- **`ufcinfo`** (`ufcinfo.onrender.com`): la web completa, donde se sigue trabajando. No cambia.

La página no la indexan los buscadores (`noindex`) y sale en español, inglés o catalán según el navegador. Para conectar el dominio: Render › `cageinfo` › Settings › Custom Domains › añadir `cageinfo.com` (y `www.cageinfo.com`); crear en Cloudflare › DNS los registros que indica Render con «DNS only» (nube gris) y pulsar Verify. El certificado HTTPS lo pone Render solo. Lo comprueba `tests/test_accounts.py` (`test_standalone_coming_soon_site_has_everything_it_needs`).

La web completa también sabe mostrar la página a ciertos dominios (`COMING_SOON_HOSTS`, separados por comas, y `LAUNCH_AT` en su Environment), por si algún día se quiere servir desde el mismo servicio (`test_new_domain_shows_coming_soon_until_launch`).

**El día del estreno:** decidir qué servicio sirve la web completa en `cageinfo.com`, moverle el dominio, cambiar su `OCTAGON_PUBLIC_ORIGIN` a `https://cageinfo.com` y, en Search Console, añadir la nueva propiedad y enviar su `sitemap.xml`. Las sesiones iniciadas en la dirección antigua no pasan al dominio nuevo: cada usuario vuelve a iniciar sesión una vez. Pendiente antes: apuntar los workflows (`uptime.yml` y los demás que usan la dirección de Render) y el robot al dominio nuevo.

La indexación y la posición en búsquedas dependen de Google. Un sitemap no garantiza indexación. Documentación: https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap y https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl.

## Fiabilidad en producción

- **Despliegue tras las pruebas:** Render publica un commit solo cuando pasan las comprobaciones de GitHub (*Auto-Deploy: After CI Checks Pass*). Los commits de datos del bot no lanzan pruebas y se publican directamente.
- **Reinicios por despliegue:** el servicio usa un disco, así que cada despliegue reinicia el servidor unos segundos. Las peticiones de cuentas y Pick'em se reintentan solas durante unos 30 segundos ante respuestas 502–504; una lectura también se reintenta si se pierde la conexión, pero un guardado no, para no aplicarlo dos veces.
- **Un dato malo nunca bloquea un archivo entero:** cada archivo de `assets/data` se revisa entrada por entrada (récords, fotos, carteleras, archivo histórico, rankings por categoría, rumores, grupos de rumores y vídeos). Si una entrada no es válida, la web deja fuera solo esa y mantiene para ella lo que ya mostraba; el resto se actualiza. Así se evita lo que pasó del 6 al 9 de diciembre de 2026, cuando un solo perfil con una dirección antigua de estadísticas dejó toda la web con récords sin actualizar.
- **Aviso cuando se descarta un dato:** `node tests/check-site-data.mjs` pasa los mismos validadores de la web por los datos publicados y lista cada entrada que se quedaría fuera. Se ejecuta tras cada sincronización de eventos y de récords, cada 3 horas en *Vigilar automatizaciones*, en cada cambio de datos o código y antes de cada despliegue; si encuentra algo, el flujo falla y GitHub envía el aviso por correo.
- **Salud:** `/api/health` solo indica que el proceso responde (lo usa Render). `/api/health/full` comprueba además que la base de datos se puede leer y escribir y que quedan al menos 50 MB libres; responde 503 si algo falla y lo vigila cron-job.org cada 15 minutos.
- **Robot durante las veladas:** desde tres horas antes de la primera pelea hasta cinco horas después del inicio de la principal, el servidor comprueba cada 5 minutos que algún robot de una cuenta de `LIVE_ADMINS` haya dado señal en los últimos 15 minutos (`robot_watch.py`). Si no, envía un email (una vez por velada, si el Gmail está configurado y la cuenta tiene el email confirmado). Además, *Vigilar el robot durante las veladas* (`robot-watch.yml`) consulta `/api/health/robot` cada 5 minutos y abre una incidencia en GitHub (GitHub avisa por email al propietario) que se cierra sola cuando el robot vuelve. Esa ruta solo dice si hay velada y si hay robot conectado, sin datos de cuentas.
- **A quién avisan las incidencias:** desde que el repositorio es de la organización `bc-builds`, *Vigilar que la web responde* y *Vigilar el robot durante las veladas* mencionan a las personas de la variable de repositorio `ALERT_MENTIONS` (nombres de usuario separados por espacios, sin `@`; se crea en **Settings → Secrets and variables → Actions → Variables**). Si no existe, mencionan a `bryancubeles7e9-ai`. Mencionar a la organización no avisa a nadie.
- **Si cron-job.org deja de lanzar las tareas:** *Vigilar automatizaciones* comprueba con `scripts/check_scheduler.py` que llegan las ejecuciones que lanza cron-job.org: la vigilancia del robot cada 5 minutos (máximo 2 horas sin ninguna) y la actualización de datos de las 08:00 y las 14:00 (máximo 20 horas). Si faltan, lanza una actualización sustituta y abre la incidencia «tareas programadas», que se cierra sola cuando vuelven. La causa habitual es una clave de GitHub caducada en cron-job.org. Las ejecuciones lanzadas por el propio GitHub no cuentan.
- **Sin publicaciones durante las veladas:** cada publicación reinicia el servidor (con disco, queda un minuto sin servicio). *Actualizar eventos UFC* y *Vídeos de peleas de UFC* comprueban antes `scripts/card_window.py`: desde una hora antes de la primera pelea hasta cuatro horas después del inicio de la cartelera principal no se ejecutan, y lo hacen en la siguiente ejecución (08:00 desde cron-job.org). Para forzarlo, lanza *Actualizar eventos UFC* a mano con «Actualizar aunque haya una velada en curso». El reintento de la mañana solo publica si hay datos nuevos (su archivo de control diario va con `[skip render]`).
- **Errores de visitantes:** los errores de los scripts propios de la web se envían a `/api/client-errors` y aparecen en los registros de Render como líneas `client_error` (mensaje, archivo, línea, sección y navegador, sin cookies ni IP). Hay un máximo de 5 por visita, 20 por dirección y 500 en total por hora.

## Copias de seguridad de cuentas y Pick’em

El workflow **Copia de seguridad de cuentas y Pick'em** (`backup.yml`) se ejecuta cada día a las 11:23 UTC (después de las veladas del sábado). Descarga una copia coherente de la base de datos desde `/api/admin/backup` sin detener la web, comprueba su integridad y las tablas principales, la cifra con AES-256, verifica que se puede descifrar y la guarda como artefacto de GitHub Actions durante 90 días. El repositorio es público, así que el archivo lo puede descargar cualquiera con cuenta de GitHub: solo está protegido por el cifrado, por eso la contraseña debe ser larga y no repetirse en ningún otro sitio.

La comprobación de salud (`data-health.yml`) da una alerta si la última copia correcta tiene más de 50 horas.

Además, el propio servidor guarda una copia diaria verificada en su disco, en `/var/data/backups/accounts-AAAA-MM-DD.sqlite3`, y conserva las 7 últimas. Sirve para deshacer rápido un error (sin descargar ni descifrar nada), pero no protege si se pierde el disco entero: para eso están las copias de GitHub. Se desactiva con `UFCINFO_NO_LOCAL_BACKUP=1`.

Necesita tres valores que solo conoce el propietario (nunca se escriben en el código ni en el chat):

| Dónde | Nombre | Valor |
| --- | --- | --- |
| Render → servicio `ufcinfo` → *Environment* | `OCTAGON_BACKUP_TOKEN` | Clave aleatoria de 32 caracteres o más. Sin ella, la ruta de copia responde 404. |
| GitHub → *Settings* → *Secrets and variables* → *Actions* | `UFCINFO_BACKUP_TOKEN` | La misma clave que en Render. |
| GitHub → *Settings* → *Secrets and variables* → *Actions* | `UFCINFO_BACKUP_PASSPHRASE` | Contraseña de cifrado de 20 caracteres o más. **Guárdala también en un gestor de contraseñas: sin ella las copias no se pueden abrir.** |

**Prueba de recuperación automática:** después de cada copia, *Probar que las copias se pueden recuperar* (`backup-drill.yml`) descarga la última copia cifrada, la descifra con la contraseña guardada en GitHub y arranca la web con ella (solo en el ordenador de GitHub, nunca en la web real) con `scripts/backup_drill.py`; si no se descifra, está dañada o la web no arranca con ella, falla y GitHub avisa. No sube nada: la copia descifrada se borra al terminar. Además, *Vigilar automatizaciones* (lanzada a su hora por cron-job.org) lanza una copia nueva si la última tiene más de 26 horas, porque la programación diaria de GitHub a veces se salta días, y falla si pasan 3 días sin ninguna.

### Restaurar una copia

1. En GitHub → *Actions* → *Copia de seguridad de cuentas y Pick'em*, abre la ejecución deseada y descarga el artefacto `ufcinfo-AAAA-MM-DD.sqlite3.enc`.
2. Descífralo en tu ordenador: `openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -in ufcinfo-AAAA-MM-DD.sqlite3.enc -out accounts.sqlite3` (pide la contraseña de cifrado).
3. Comprueba la copia: `sqlite3 accounts.sqlite3 "PRAGMA integrity_check;"` debe responder `ok`.
4. Activa el modo de mantenimiento en Render, sustituye `/var/data/accounts.sqlite3` por la copia (desde la *Shell* del servicio) y vuelve a desactivarlo.

Para volver a un día de la última semana basta con el paso 4, usando `/var/data/backups/accounts-AAAA-MM-DD.sqlite3` como copia.

## Panel de administrador (`/admin`)

Solo lo ve la cuenta indicada en la variable de Render `SITE_OWNER` (nombre de usuario). A esa cuenta le aparece «Abrir el panel de administrador» en «Tu cuenta». Cualquier otra sesión, o ninguna, recibe 404 en `/api/admin/*`, igual que una dirección que no existe. La página `/admin` no lleva datos y no se indexa (`noindex` y `Disallow` en `robots.txt`). Las cuentas de `LIVE_ADMINS` siguen usando sus robots desde «Tu cuenta», pero no ven el panel.

El panel (`admin.html`, `assets/js/admin.js`, servidor en `admin_panel.py`) se actualiza cada minuto y tiene cinco pestañas:

- **Estado:** cuándo se actualizó bien por última vez cada tipo de dato (según `sync-health.json`), las copias de seguridad (cuándo la descargó GitHub por última vez y las 7 copias del servidor), la salud de la base de datos y del disco, la versión publicada, las revisiones tras las veladas y las paradas del servidor de los últimos 30 días. El servidor deja una marca cada minuto (`admin_meta.alive`); al arrancar, si la última tiene más de 3 minutos, guarda la parada en `downtime`. Las de 3 a 5 minutos suelen ser publicaciones.
- **Visitas:** visitantes y páginas vistas de hoy, 7 y 30 días, gráfico por día (con los datos también en tabla), secciones más vistas, móvil u ordenador, aplicación instalada y webs de las que llegan. Cada vista de sección envía `POST /api/visit` (`assets/js/visits.js`) sin cookies. Para contar a cada visitante una sola vez al día se usa una huella de una clave aleatoria de ese día, la dirección (de `CF-Connecting-IP`, que pone Cloudflare delante de Render; la misma que usan los límites de intentos de inicio de sesión) y el navegador; la huella y la clave se borran al día siguiente y la dirección no se guarda. Se guardan solo los totales diarios (`visit_days`, `visit_counts`, 400 días). No cuentan los buscadores ni las visitas del propio `SITE_OWNER`, y hay un límite de 300 vistas por hora y dirección.
- **Robots:** los robots de todas las cuentas de `LIVE_ADMINS`, si están conectados, su versión y si su clave sigue valiendo; los intentos con clave antigua; la próxima velada; y el botón del correo de prueba.
- **Usuarios y Pick'em:** número de cuentas, altas recientes (la fecha de alta se guarda desde el 11/12/2026), emails confirmados y sesiones abiertas; cuántos han apostado en la próxima velada y la clasificación general. No muestra emails.
- **Errores:** los errores que ven los visitantes (`/api/client-errors`), agrupados por mensaje, archivo, línea y sección, con cuántas veces han pasado. Se guardan en la tabla `client_errors` (como mucho 200, y se olvidan a los 30 días sin repetirse) y se pueden marcar como resueltos.

Arriba sale un resumen con lo que necesita atención: datos sin actualizar en más de 30 horas o con dos fallos seguidos, una copia de GitHub de hace más de 50 horas, problemas de disco, una velada próxima sin robot, una revisión tras velada con datos que faltaban y errores de visitantes en las últimas 24 horas.

## Aviso si la web se cae

El workflow **Vigilar que la web responde** (`uptime.yml`) pide `/api/health` cada 5 minutos (GitHub puede retrasar alguna ejecución). Solo da la web por caída si fallan tres intentos seguidos, separados 45 segundos, para no confundir una publicación con una caída. Entonces abre una incidencia con la etiqueta «web caída» que menciona al dueño del repositorio, y GitHub le envía un correo. Mientras siga caída no abre otra. Cuando la web vuelve a responder, la comenta y la cierra (otro correo). No necesita contraseñas: usa el token propio de la ejecución.

## Pantalla de actualización durante los despliegues

Mientras Render reinicia el servidor tras un despliegue, su proxy responde 502–504 con una página propia que no se puede personalizar. Para que el visitante entienda qué pasa:

- **Service worker** (`assets/sw.js`, servido con `Service-Worker-Allowed: /`): guarda solo `assets/updating.html` y, cuando al abrir o recargar la web Render responde 502, 503 o 504 (o el servidor no contesta y el dispositivo sí tiene conexión), muestra esa página en lugar del error. No guarda ni sirve ningún otro archivo, así que nunca muestra versiones antiguas de la web.
- **`assets/updating.html`**: explica en español, inglés o catalán (según el idioma elegido en la web o el del navegador) que la web se está actualizando y que los datos están a salvo; comprueba `/api/health` con intervalos crecientes y recarga sola cuando el servidor vuelve.
- **Aviso dentro de la web:** si el reinicio ocurre mientras alguien la usa, aparece un mensaje discreto mientras las peticiones se reintentan y desaparece al volver el servidor.

**Un solo despliegue por actualización de datos.** Los commits de datos de los flujos automáticos (veladas, vídeos, temporadas, rumores confirmados) llevan `[skip render]` en el mensaje y se publican con el hook `RENDER_DEPLOY_HOOK_URL` justo después de subirlos (con reintentos). Así no se despliegan dos veces: el despliegue automático de Render para estos commits llegaba con horas de retraso y repetía el reinicio. Los cambios de código siguen desplegándose solos al llegar a `main`.

Límite: un visitante que entra por primera vez justo durante el reinicio aún no tiene el service worker instalado y ve la página de Render; desde su primera visita ya ve la pantalla propia.

## Aplicación instalable e imagen al compartir

CageInfo se puede **instalar en el móvil o el ordenador** como una aplicación: icono en la pantalla de inicio y apertura a pantalla completa, sin pasar por las tiendas. En Android y en Chrome aparece la opción «Instalar» o «Añadir a pantalla de inicio»; en iPhone, Compartir › «Añadir a pantalla de inicio». La configuración está en `assets/manifest.webmanifest`, con accesos directos a Carteleras, Pick’em y Luchadores.

Al compartir la portada (o cualquier página sin foto propia), la vista previa muestra la tarjeta `assets/images/brand/ufcinfo-share.jpg` (1200×630). Las fichas y las veladas siguen usando su propia foto.

Los iconos y la tarjeta se generan con las tipografías de la web: `node scripts/build-brand-images.mjs` (requiere Playwright). Estas imágenes no se convierten a WebP, porque el manifiesto y las vistas previas declaran su formato.

## Fotos alojadas en la web

Todas las fotos oficiales de los luchadores se sirven desde la propia web: la web no carga nada de otros dominios, así que es más rápida, funciona sin conexión, no depende de que UFC cambie sus direcciones y el navegador no recibe cookies de terceros. `scripts/localize-photos.py` descarga cada foto que todavía apunte a UFC.com y la guarda como WebP (máximo 700 px de alto) en `assets/images/fighters/<id>.webp`; la dirección original se conserva en `photoSource`. La actualización automática lo ejecuta antes de publicar, así que la foto de un luchador recién incorporado solo se carga desde UFC.com hasta la siguiente actualización. Si una descarga falla, se mantiene la foto de UFC.com y se avisa en el registro.

El 26 de noviembre de 2026 se guardaron 526 fotos (19 MB); la nota de buenas prácticas de Lighthouse en móvil pasa de 93 a 96.

## Uso sin conexión

El service worker (`assets/sw.js`) guarda en el dispositivo una copia de la web y de los últimos datos: en la primera visita, la interfaz, los estilos, las tipografías, el paquete de código, los archivos de datos y los JSON de veladas, rankings, récords y rumores (lista `PRECACHE`), y después cada archivo y foto de la web que se va consultando (hasta 250 fotos).

- **Con conexión** todo se pide a la red como siempre, así que los datos están al día; la copia solo se actualiza.
- **Sin conexión** la web (o la aplicación instalada) se abre desde esa copia: portada, carteleras, fichas, rankings y Fight Lab, incluidos los enlaces `/luchadores/...` y `/carteleras/...`. Un aviso indica que se están viendo los últimos datos guardados. Cuentas, Pick’em y rumores nuevos necesitan conexión.
- **Durante un despliegue** (Render responde 502/503/504) se sigue mostrando la pantalla «Estamos actualizando la web», que se recarga sola al volver el servidor.

`tests/test-offline.mjs` comprueba que existen todos los archivos de `PRECACHE` y que se guardan todos los estilos, tipografías y módulos que pide la portada: si se añade o renombra uno, hay que añadirlo a la lista.

## Paquete de la interfaz

El navegador carga `assets/js/app.bundle.js`: todo el código de la interfaz en un solo archivo minificado, en lugar de una cadena de unos 45 módulos. Los archivos de datos (`fighter-directory-data.js`, `official-events.js` y los demás `*-data.js`) quedan fuera del paquete y se descargan en paralelo, así que las actualizaciones automáticas de datos no necesitan regenerarlo. Los estilos siguen el mismo camino: `fonts.css`, `main.css`, `mobile.css`, `refinement.css`, `pickem.css`, `editorial.css` y `adsense.css` se editan por separado y el mismo comando los une y minifica en `assets/css/app.css`, el único CSS que carga la portada (antes eran siete peticiones que bloqueaban el primer pintado). La comprobación `--check` falla si `app.bundle.js` o `app.css` no están al día.

**Arranque ligero.** Las secciones que el visitante no está viendo (Carteleras, Luchadores, Mi esquina, Pick’em) se redibujan cuando el navegador está libre o al abrirlas, nunca en el arranque ni con cada actualización de datos; los formatos de fecha y hora se reutilizan y los nombres normalizados se recuerdan; el service worker se registra cuando la página ya ha cargado; y las respuestas grandes de la API viajan comprimidas. En un móvil simulado (Lighthouse, 4G lenta) el tiempo bloqueado bajó de 500–1000 ms a unos 200 ms y la puntuación de rendimiento de la portada pasó de 52 a 68–69; accesibilidad, buenas prácticas y SEO siguen en 100.

**Después de cambiar cualquier archivo de `assets/js`**, hay que regenerar el paquete:

```bash
npm install --no-save --no-package-lock esbuild@0.25.5
node scripts/build-bundle.mjs
```

Las traducciones al inglés y al catalán (`assets/js/i18n/dictionaries.js` y sus módulos) tampoco van en el paquete: solo se descargan si el visitante elige esos idiomas, y mientras llegan la página espera oculta (2 s como máximo) para no mostrar un destello en español. El paquete pasó así de 458 KB a 190 KB.

**Idioma y medidas iniciales.** La web arranca en el idioma del navegador: catalán → catalán; español, gallego o euskera → español; inglés o cualquier otro idioma → inglés. Lo que el visitante elige en el selector se guarda y manda siempre. Los buscadores y herramientas automáticas (Googlebot, Lighthouse, Chromium sin interfaz) reciben siempre el español original, para que el sitio se indexe en su idioma de origen. Las medidas empiezan en pies y libras solo con navegadores en inglés de EE. UU. La regla está en `assets/js/i18n.js` (`preferredLanguage`) y repetida en línea en `index.html`, `assets/404.html` y `privacy.html`; `tests/test-language-detect.mjs` comprueba que las cuatro coinciden.

La validación de GitHub (`--check`) falla si el paquete no coincide con el código, y Render solo publica cuando la validación pasa. Además, la portada precarga el póster del próximo evento, las secciones ocultas se dibujan cuando el navegador queda libre y las fotos se reutilizan durante una hora sin volver a descargarse.

**Resultado (26 de noviembre de 2026, móvil con la CPU ralentizada ×4):** portada completa en 4G de 2,6 s a 1,7 s y en 4G lenta de 7,7 s a 7,0 s; peticiones de 85 a 55; tiempo de bloqueo de 760 ms a unos 420 ms. En 4G lenta el límite es ya el peso de las fotos y los datos.

## Forma reciente e historial de combates

Cada ficha muestra la **forma reciente** del luchador (sus últimos 5 resultados, del más reciente al más antiguo, y su racha de victorias o derrotas), y las carteleras y Pick’em muestran la forma con la que llega cada luchador a su combate (solo resultados anteriores a esa velada). V = victoria, D = derrota, E = empate, SR = sin resultado; en inglés W/L/D/NC.

Los datos salen de `assets/data/fight-history.json`, un historial **permanente** de todos los combates terminados que CageInfo ha registrado desde 2026. Lo genera `scripts/build-fight-history.mjs` a partir de `ufc-events.json`: añade los resultados nuevos y nunca borra los anteriores, así que cuando el feed de eventos pase a la temporada siguiente la forma reciente sigue completa. Si UFC corrige un resultado, la corrección sustituye al registro anterior. Las automatizaciones de datos (`ufc-events.yml` y `morning-retry.yml`) lo actualizan en cada publicación, y la validación comprueba con `--check` que no falta ningún resultado. La ficha indica que se trata de los combates registrados en CageInfo y remite al perfil oficial para la trayectoria completa.

**Temporadas anteriores.** El workflow manual **Importar historial de una temporada** (`import-history.yml`) añade al historial los resultados de un año pasado con `scripts/import-history-year.py`: lee cada página oficial de velada en UFC.com (el mismo lector que la verificación diaria de resultados) e incluye cartelera principal, preliminares y preliminares previas. Las veladas se localizan sin página de listado: las numeradas por número y las Fight Night por su dirección con fecha (`ufc-fight-night-<mes>-<día>-<año>`). Con «Publicar» desmarcado solo muestra lo que encontraría; si la temporada parece incompleta (menos de 30 veladas o de 350 combates con resultado) no escribe nada. Nunca sustituye un resultado ya guardado. La nota de la ficha («desde 2025») se calcula a partir del año más antiguo del historial.

**Carteleras de temporadas anteriores.** El mismo importador guarda las carteleras completas del año (sede, bloques, divisiones, horas y póster oficial) en `assets/data/ufc-events-archive.json`. En Carteleras aparece un selector de temporada («2026 · 2025 · 2024 · 2023»): el archivo solo se descarga al elegir una temporada pasada o al abrir el enlace de una de sus veladas (`/carteleras/ufc-320`), que también figuran en el índice para compartir y en el mapa del sitio. Las temporadas disponibles se listan en `archiveSeasons` (`assets/js/events-feed.js`); `tests/test-event-archive.mjs` comprueba que coinciden con el archivo. Para añadir otra temporada: ejecutar el workflow con ese año y añadirlo a `archiveSeasons`.

## Vídeos de peleas completas

En las carteleras pasadas, los combates que UFC ha publicado completos en sus canales oficiales de YouTube tienen un botón **«Ver pelea completa»** que despliega el vídeo. Todo se gestiona solo:

- **Detección diaria** (`.github/workflows/fight-videos.yml`, 06:37 UTC): `scripts/sync-fight-videos.py` recorre los vídeos publicados desde 2023 en **UFC** (`@ufc`, inglés), **UFC Español** (`@UFCEspanol`), **UFC Brasil** (`@ufcbr`) y **UFC Eurasia** (`@UFCEurasia`, ruso) con la API de YouTube, se queda solo con las peleas completas («Free Fight», «Full Fight», «Pelea completa», «Pelea Gratis», «Luta completa», «Полный бой»…) y descarta resúmenes, ruedas de prensa, recopilatorios, etc.
- **Emparejado**: un vídeo se enlaza a un combate solo si los nombres a los lados de «vs» (o «x») son los dos luchadores de ese combate (apellido y, salvo en cirílico, nombre), el evento fue antes de la publicación y la duración del vídeo encaja con la de la pelea. En revanchas decide el número tras los nombres («… 2»), después el número del evento y, si no hay ninguno, el encuentro más reciente; un número mayor que los encuentros conocidos (anteriores a 2023) solo se acepta con duración ajustada y si ningún otro título de la pareja da a esa pelea un número más alto. Los nombres se comparan sin tildes y los títulos en cirílico se transliteran; si no hay coincidencia clara, no se enlaza (mejor sin vídeo que con el equivocado).
- **Resúmenes de Eurosport España** (`@EurosportEspaña`, derechos de UFC en España): no publica peleas completas, así que de ese canal se enlazan los resúmenes («RESUMEN EN ESPAÑOL Y HIGHLIGHTS», 1-20 min) con `kind: "summary"`, solo si los dos luchadores coinciden con un combate de las dos semanas anteriores a la publicación. En la web tienen su propio botón «Ver resumen», después de «Ver pelea completa».
- **Resúmenes de Eurosport al momento:** la búsqueda diaria de GitHub arranca con horas de retraso, así que durante los 4 días siguientes a cada velada oficial el propio servidor (`recent_summaries.py`) lee cada 5 minutos el feed público del canal (sin clave; los 15 últimos vídeos), enlaza los resúmenes con las mismas reglas y sin esperar a los resultados oficiales, y los guarda en la base de datos (tabla `recent_videos`, sobrevive a reinicios y despliegues). La web los recibe en `GET /api/recent-videos` y los añade a `fight-videos.json` hasta que la búsqueda diaria los tiene. Cada resumen encontrado deja una línea `recent_summary` en los registros de Render. `UFCINFO_NO_SUMMARIES=1` lo desactiva.
- La búsqueda diaria reintenta hasta 4 veces los errores pasajeros de YouTube (HTTP 5xx, tiempo agotado) y también enlaza los resúmenes de veladas ya celebradas cuyos resultados oficiales aún no están confirmados.
- **Mantenimiento**: cada día se comprueba que los vídeos guardados siguen públicos e insertables; los retirados por UFC desaparecen de la web. Si un canal falla un día, se conservan sus vídeos.
- **En la web**: botón desplegable bajo cada combate, marca «▶ N combates en vídeo» en las carteleras, pestaña «Vídeos» en la ficha de cada luchador y sección «Vídeos de tus luchadores» en Mi esquina. La lista (`assets/data/fight-videos.json`) se descarga cuando hace falta, y el reproductor (`youtube-nocookie.com`) solo se carga al pulsar el botón. Si hay vídeo en varios idiomas, primero el del idioma del visitante (español para español y catalán) y botones para cambiar. Cerrar el desplegable detiene el vídeo. La política de privacidad lo explica.
- **Clave**: necesita el secreto `YOUTUBE_API_KEY` en GitHub (Settings › Secrets and variables › Actions). Es gratuita: en Google Cloud Console se crea un proyecto, se activa «YouTube Data API v3» y se crea una clave de API restringida a esa API. Cada ejecución usa unos cientos de unidades de las 10.000 diarias gratuitas. Sin la clave, el workflow no cambia nada.
- **Diagnóstico**: lanzado a mano con `publish` desmarcado, el workflow no publica y muestra por canal cuántos vídeos y peleas completas ha visto, títulos con «vs» que no ha reconocido, los descartes por duración o revancha y, si un canal no tiene peleas, canales con nombre parecido.

## Últimos cambios de los rankings

Cada vez que UFC publica rankings con alguna posición distinta, `scripts/sync-ufc-rankings.py` guarda en `ufc-rankings.json` (`changes`) quién sube, baja, entra o sale en cada categoría, con la fecha de UFC; el campeón cuenta como posición 0 («C»). Se conservan las 12 últimas actualizaciones (unos tres meses). Si solo cambia la hora de consulta, no se añade nada.

En Rankings, la tabla marca junto a cada nombre el movimiento de la última actualización (▲, ▼, NUEVO, CAMPEÓN, EX-CAMPEÓN) y el panel «Últimos cambios» lista las cuatro últimas actualizaciones de la categoría elegida, con botones a las otras categorías que cambiaron. El historial inicial (24 de noviembre y 8 de diciembre de 2026) se calculó con las versiones guardadas en git.

## Enlaces para compartir e indexar

Cada luchador, cada velada y cada ranking tienen su propia dirección: **/luchadores/ilia-topuria**, **/carteleras/ufc-335** o **/rankings/peso-ligero** (las categorías femeninas terminan en `-femenino`). El servidor responde con la web normal, pero con el título, la descripción, la foto y la dirección canónica de esa página, así que al compartirla en WhatsApp o en redes se ve su vista previa, y Google puede indexarla. Al abrirla, la web muestra la sección y abre la ficha o la cartelera. Mientras una ficha o una cartelera está abierta, la barra de direcciones muestra su enlace; al cerrarla, vuelve a la portada.

**Vistas previas en tres idiomas.** `assets/data/share-index.json` guarda el título y la descripción de cada dirección en español, inglés (`en`) y catalán (`ca`): divisiones, países y fechas traducidos. Al compartir desde la web en inglés o catalán, el enlace lleva `?lang=en` o `?lang=ca` y el servidor sirve la vista previa en ese idioma (con su `og:locale` y un `og:url` propio, para que WhatsApp y las redes guarden cada idioma por separado); la dirección canónica no cambia, así que Google sigue viendo una sola página. Los enlaces compartidos desde el español no llevan nada.

**Panel «Estado de los datos».** Es una herramienta para el propietario y no se muestra a los visitantes. Para verlo en un dispositivo, abre la web una vez con `?estado` (por ejemplo `https://ufcinfo.onrender.com/?estado`): queda recordado en ese navegador y aparece al pie de la portada. Con `?estado=off` se vuelve a ocultar.

- Los botones **Compartir ficha**, **Compartir cartelera** y **Compartir ranking** usan el menú de compartir del móvil o copian el enlace. La vista previa de un ranking muestra la foto del campeón (o del número uno libra por libra) y el podio.
- Los datos de cada dirección están en `assets/data/share-index.json`, que genera `node scripts/build-share-index.mjs`. Las actualizaciones automáticas de datos lo regeneran en el mismo commit, y la validación (`--check`) falla si queda desactualizado.
- El mapa del sitio (`/sitemap.xml`) incluye todas las fichas, veladas y rankings.
- Una dirección que no existe muestra la página 404 de CageInfo.

## Privacidad y aviso legal

La página **/privacidad** (también /privacy) explica en español, inglés y catalán qué datos se guardan, para qué, durante cuánto tiempo, quién interviene (Render y GitHub), la única cookie técnica y cómo ejercer los derechos. La plantilla es `privacy.html`. El responsable y el correo de contacto **no están en el repositorio**: los toma de las variables `PRIVACY_OWNER` y `PRIVACY_CONTACT` de Render; si faltan, la página muestra «Pendiente de indicar».

Desde **Mi cuenta › Tus datos**, cada usuario puede descargar sus datos en JSON (`GET /api/me/export`) y eliminar su cuenta confirmando la contraseña (`POST /api/me/delete`). El borrado elimina al momento la cuenta, el seguimiento, el nombre y los pronósticos de Pick’em y las sesiones; de las copias de seguridad desaparece cuando caducan, a los 90 días. El pie de página y el formulario de registro enlazan a la política.

Como solo existe una cookie estrictamente necesaria y no hay analítica ni publicidad, no hace falta aviso de cookies. **Antes de activar AdSense** habrá que añadir un gestor de consentimiento y actualizar la política.

## Rendimiento

Medido con Lighthouse el 26 de noviembre de 2026 en la portada: en ordenador, 97 de rendimiento y 100 en accesibilidad, buenas prácticas y SEO; en móvil con 4G lenta simulada, alrededor de 65 de rendimiento (antes 34), 100 de accesibilidad y desplazamiento visual casi nulo (0,005, antes 0,88). El peso de la portada bajó de 3,7 MB a unos 1,3 MB gracias a la compresión gzip, las copias WebP de las fotos y las tipografías propias. El siguiente paso, si hace falta, es agrupar los módulos JavaScript para reducir la cadena de descargas en móvil.

**Primera carga (1 de diciembre de 2026).** La página espera a los datos publicados (`ufc-events.json`, `fighter-records.json`, `fighter-photos.json`; 2,5 s como máximo) antes de pintar, y mientras tanto muestra marcadores con la forma del contenido (clase `booting` en `<html>`, estilos al final de `editorial.css`). Así ya no pinta la copia de datos incluida en el código para cambiarla un momento después por otra velada y otras fotos, ni descarga dos veces las fotos de los campeones. Medido en móvil: la portada pasó de 90 peticiones y 2,3 MB a 58 y 1,6 MB. Las comprobaciones periódicas (cada 5 minutos y al volver a la pestaña) solo redibujan cuando el archivo publicado ha cambiado, y el bloque «Para ti» sustituye solo las partes que cambian.

**Miniaturas de luchadores (1 de diciembre de 2026).** Donde un luchador se ve pequeño (lista de Luchadores, bloques de Inicio, Mi esquina, Pick'em y Fight Lab) se usa una copia de 240 px (`assets/images/thumbs/`, unos 12 KB frente a 34 KB de la foto completa). `scripts/optimize-images.py` las crea junto a las copias WebP; el flujo «Publicar datos» lo ejecuta y las sube con las fotos nuevas. Si falta una miniatura, la página carga la foto completa (`data-full`). Medido en móvil: Luchadores pasó de 1,6 MB a 1,1 MB e Inicio de 1,5 MB a 1,1 MB.

## Modo en directo (día de velada)

Desde tres horas antes del primer bloque hasta que llegan los resultados (siete horas después de la cartelera principal como máximo):

- **Barra en Inicio** (`assets/js/live-event.js`, `live-ui.js`): «HOY» con cuenta atrás antes de empezar y, durante la velada, «EN DIRECTO» con la pelea en curso, la siguiente y cuántas faltan para el estelar. La pelea en curso sale de los resultados que ya han llegado y de las franjas estimadas (`bout-schedule.js`), porque los resultados llegan con retraso. Nunca muestra un ganador.
- **En la cartelera** de una velada próxima o en curso: hora de cada bloque en la hora local del visitante, la pelea en curso y la siguiente marcadas, y la cartelera se abre en la pelea en curso.
- **Dónde verla** (`assets/js/watch-guide.js`): emisora oficial según el país (zona horaria del dispositivo). Solo servicios oficiales; los derechos cambian, así que la tabla se revisa a mano (`WATCH_CONSULTED` y fuentes en el archivo). Los países sin entrada o con fuentes contradictorias (Canadá) enlazan la página de la velada en UFC.com, que lista la emisora de cada país.
- **Añadir al calendario** (`assets/js/calendar-links.js`): Google Calendar o archivo `.ics` (Apple Calendar, Outlook), del primer bloque a tres horas después de la cartelera principal.

### Robot de resultados (Tampermonkey)

UFC.com no pone los resultados en el HTML de la página durante la velada (los rellena su propio JavaScript), así que el servidor no puede leerlos. Las cuentas de `LIVE_ADMINS` (variable de entorno de Render) tienen en «Tu cuenta» «Instalar robot» y «Copiar el robot» (para instalarlo desde la aplicación instalada). Genera una clave propia del robot (en la base de datos solo se guarda su huella; instalarlo otra vez anula la anterior) y descarga `ufcinfo-robot.user.js` (`robot_script.py`) con la clave dentro, por un enlace de un solo uso que caduca en 10 minutos. Con Tampermonkey instalado, el robot actúa en las páginas de velada de UFC.com: cada 15 s lee los resultados que la propia página va mostrando y, tras pulsar «Activar envío» en su recuadro (empieza en modo prueba), los manda a `/api/robot/live-results`. Solo vale para veladas en su ventana del día. Se guardan en `live_marks` y `/api/live-results` los sirve a todos (las páginas preguntan cada 30 s, sin redesplegar), respetando «Sin spoilers»; un combate con resultado cierra los anteriores. Sin robot, la pelea «en curso» sigue la estimación por horario. No cuentan para el Pick'em ni el historial: lo oficial llega al terminar la velada. El HTML estático de UFC.com puede tardar días en incluir los resultados (la velada del 21 de noviembre de 2026 tardó tres): si sigue incompleto, `scripts/reconcile-official-results.py` abre la misma página oficial en un navegador oculto (Playwright; el workflow lo instala solo cuando hay una velada de los últimos 14 días pendiente) y la lee con las mismas comprobaciones. El aviso de cartelera incompleta lista cada combate y el dato que le falta. Mientras tanto, durante una semana tras el día de la velada (`provisional_event` en `live_results.py`), `/api/live-results` sigue sirviendo los resultados del robot con `"provisional": true` y la cartelera los muestra con la etiqueta «Provisional · pendiente de confirmación oficial» (la web los pide cada 5 minutos); en cuanto llegan los oficiales, se sustituyen. «Tus robots» compara, para las veladas completadas en los últimos 14 días, los resultados del robot con los oficiales (ganador o resultado, y asalto si ambos lo tienen) y lista las diferencias.

### Robot para PC (arranca con Windows)

«Descargar robot para PC» en «Tu cuenta» descarga `ufcinfo_robot.py` (`robot_pc_script` en `robot_script.py`) con una clave propia (la del robot del navegador sigue valiendo; cada tipo tiene la suya). Necesita Python. `python ufcinfo_robot.py --instalar` instala Playwright y Chromium, lo apunta en el inicio automático del usuario (`HKCU\...\Run`, valor «UFCinfo Robot»: no pide administrador; arranca sin ventana al iniciar sesión) y lo arranca. En un servidor Ubuntu o Debian (por ejemplo, un VPS) se instala con `scripts/robot-vps-setup.sh`: como root, `bash robot-vps-setup.sh /root/ufcinfo_robot.py` crea un usuario sin privilegios `ufcrobot`, instala Python, Playwright y Chromium en `/opt/ufcinfo-robot`, lo deja como servicio `ufcinfo-robot` de systemd (arranca con el servidor, se reinicia si falla y la actualización automática funciona igual), abre solo SSH en el cortafuegos y activa las actualizaciones de seguridad. Usa el mismo archivo del PC: descargar otro en «Tu cuenta» dejaría sin clave a los robots que ya funcionan.

- **Varios equipos:** el mismo archivo puede ir en varios PC o servidores. Todos envían; la web guarda un resultado por combate y nunca borra lo que envió otro, así que si uno se cae siguen los demás. Una descarga nueva sustituye la clave en todos.
- **Avisos y panel «Tus robots»:** cada robot avisa cada 5 minutos (cada minuto durante la velada) en `POST /api/robot/heartbeat` con su nombre (el del equipo, o el de `ufcinfo_robot_nombre.txt`), versión, estado (`esperando`, `siguiendo`, `problema`, `error`) y detalle. «Tu cuenta» los muestra (`GET /api/robot/status`, solo `LIVE_ADMINS`) cada 20 s: encendido o sin conexión, último envío, comprobación previa, versión y si su clave sigue valiendo. Los robots sin señales en 30 días se olvidan.
- **Comprobación previa:** desde 8 horas antes de la ventana de la velada, cada 2 horas, abre su página de UFC.com y cuenta los combates que se ven; el resultado aparece en el panel y en el registro.
- **«Comprobar ahora» (versión 4):** el botón del panel (`POST /api/robot/check-now`, solo `LIVE_ADMINS`) marca todos los robots de PC de la cuenta; la respuesta de su siguiente aviso lleva `checkNow` y el robot hace en ese momento la comprobación de la próxima velada (como mucho 5 minutos de espera). El panel muestra «Comprobación pedida» hasta que llega el resultado. Los robots de versión 3 se actualizan solos y después la hacen.
- **Varios PCs con el mismo archivo (versión 5):** cada robot dice también en qué ordenador está (un identificador sacado del nombre del equipo y su tarjeta de red, que no cambia al copiar la carpeta). Si dos equipos se presentan con el mismo nombre, por ejemplo porque se copió `ufcinfo_robot_nombre.txt`, el primero conserva el nombre y el otro sale en «Tus robots» como «nombre · su ordenador». Los robots de versión 4 se actualizan solos.
- **Aviso si no hay ningún robot conectado:** desde 3 horas antes del primer bloque de una velada oficial hasta 5 horas después del inicio de la cartelera principal, el servidor (`robot_watch.py`) mira cada 5 minutos si cada cuenta de `LIVE_ADMINS` tiene algún robot que haya avisado en los últimos 15 minutos con una clave vigente. Si no lo tiene, le envía un correo una sola vez por velada (si la cuenta tiene el correo confirmado) y deja la línea `robot_alert` en los registros. «Tus robots» muestra el mismo aviso en rojo. Se desactiva con `UFCINFO_NO_ROBOT_WATCH`.
- **Revisión después de cada velada:** 13 horas después de empezar la cartelera principal (tras las actualizaciones de las 8:00 y las 14:00), el servidor (`card_followup.py`) comprueba que hay resultados oficiales de todos los combates, que el Pick'em ha cerrado la puntuación (si la velada estuvo abierta para jugar), que los récords se han actualizado con la velada y que hay al menos un resumen de Eurosport. Si falta algo, envía un correo a las cuentas de `LIVE_ADMINS` con el correo confirmado y repite la revisión 24 horas después. Cada revisión deja una línea `card_followup` en los registros. Se desactiva con `UFCINFO_NO_CARD_FOLLOWUP`.
- **Ficha de cada robot (versión 6):** «Tus robots» muestra una ficha por robot, con los que funcionan y los de servidor primero. Cada ficha tiene: estado (En marcha, Siguiendo la velada, Problema, Sin conexión, Clave antigua), si es servidor o PC y su sistema, versión, último aviso, cuánto lleva en marcha el robot y el equipo, memoria y disco libres, Python y Playwright, último envío de resultados y comprobación de UFC.com. Los robots envían estos datos en cada aviso (`system`, solo números y nombres de versión; nunca claves ni direcciones), junto con sus últimas 15 líneas de registro, que se ven con «Ver su registro». **Reiniciar** (`POST /api/robot/restart`) hace que ese robot se reinicie en su próximo aviso (como mucho 5 minutos; si está siguiendo una velada, al terminarla). **Quitar de la lista** (`POST /api/robot/forget`) borra un robot que ya no usas; si sigue funcionando, vuelve a aparecer. La instalación queda plegada en «Instalar o sustituir un robot», con el servidor como opción recomendada.
- **Panel centrado en un robot (versión 7):** el robot principal (el que funciona, con preferencia por el de servidor) sale en grande; los demás, plegados en «Otros robots». La ficha principal muestra:
  - disponibilidad en 24 h y 7 días, calculada por franjas de 5 minutos con aviso (tabla `robot_beats`, 8 días) y contada desde su primer aviso, con una barra de las últimas 24 horas en medias horas;
  - último aviso, versión y lo que tarda CageInfo en contestarle;
  - la próxima velada (inicio, cartelera principal, cuándo la sigue), la comprobación de UFC.com con lo que tardó en cargar la página y el último envío;
  - del servidor: sistema, núcleos y carga, memoria, disco, tiempo en marcha del robot y del equipo, arranque automático y versiones de Python, Playwright y Chromium;
  - los botones «Comprobar UFC.com ahora» y «Reiniciar robot», su registro, y la IP con los comandos útiles (`ssh`, `systemctl`, `journalctl`) para copiar. La IP es la desde la que avisa el robot, solo la ve su dueño.
- **También en el panel de administrador** (`/admin`, pestaña Robots): tu robot principal sale con la misma ficha completa (disponibilidad y barra de 24 horas, próxima velada, servidor, registro, comandos con «Copiar» y los botones «Comprobar UFC.com ahora» y «Reiniciar robot»). Los robots de otras cuentas de `LIVE_ADMINS` siguen resumidos (nombre, versión y si está conectado), sin su IP ni los datos de su equipo.
- **Correo de prueba:** el botón «Enviarme un correo de prueba» de «Tus robots» envía un correo por la misma vía que los avisos (como mucho uno por minuto). Necesita el correo de la cuenta confirmado.
- **Robots con clave antigua:** al descargar un robot nuevo, la clave anterior se guarda 60 días como antigua. Si un robot sigue usándola (por ejemplo, una copia que pasaste a otra persona antes de descargar otro), «Tus robots» muestra «“nombre” intentó conectarse con una clave antigua» durante 7 días, o hasta que ese equipo use el archivo actual. En los registros sale `robot_old_key`.
- **Confirmación antes de descargar:** si ya tienes robots de ese tipo funcionando, los botones de descarga avisan de que dejarán de funcionar y recuerdan que, para otro equipo, basta con copiar el archivo que ya tienes.
- **Robot en los registros de Render:** cuando un robot arranca o se actualiza aparece una línea `robot_version` (tipo, versión nueva y anterior), y cada comprobación que informa deja una línea `robot_check` (tipo y si salió bien). Nunca incluyen claves ni cuentas.
- **Clave sustituida:** si CageInfo rechaza la clave, lo escribe claramente en el registro (como mucho una vez por hora) y el panel marca ese equipo con «Clave antigua».
- **Lectura:** cada 15 segundos (también el robot del navegador), con la misma lógica (`READ_JS`); envía solo los cambios y recarga la página cada 10 minutos.
- **Actualización automática:** el aviso devuelve `ROBOT_PC_VERSION`. Si es mayor que la suya y no hay velada en curso, descarga `GET /api/robot/update` (el robot nuevo con su misma clave), comprueba que compila y arranca (`--comprobar-version`), guarda el anterior como `ufcinfo_robot.anterior`, se sustituye y se reinicia. Si algo falla, sigue con la versión que tenía. **Al cambiar el robot de PC, sube `ROBOT_PC_VERSION`.** `UFCINFO_ROBOT_NO_UPDATE=1` la desactiva en un equipo.
- `--estado` muestra el registro (`ufcinfo_robot.log`), `--prueba URL` lo que lee sin enviar y `--desinstalar` lo quita del inicio automático y lo para.

## Accesibilidad

`tests/accessibility.mjs` revisa con axe-core (el motor de accesibilidad de Lighthouse; reglas WCAG 2.1 A/AA y buenas prácticas) doce pantallas: portada, Salón de leyendas en móvil y ordenador, ficha de leyenda (también en tema claro), ficha de luchador, cartelera, ranking, rumores, privacidad, 404 y el modo sin conexión. Se ejecuta en la prueba de navegador de GitHub junto a la de recorrido, así que Render no publica una versión con problemas de accesibilidad. Resultado del 26 de noviembre de 2026: ningún problema.

## Prueba de navegador antes de publicar

El workflow **Probar la web en un navegador** (`web-check.yml`) se ejecuta con cada cambio de la interfaz o del servidor. Arranca la web y, con Chromium, recorre las ocho secciones en ordenador y en móvil, abre una ficha de luchador y una cartelera y cambia el idioma (`tests/browser-smoke.mjs`). Falla ante errores de JavaScript, respuestas 4xx/5xx de la propia web, secciones vacías o desbordes horizontales. Como Render publica solo cuando pasan las comprobaciones, una página rota no llega a los visitantes. Para ejecutarla en local: arranca `python3 server.py` y luego `node tests/browser-smoke.mjs http://127.0.0.1:8780`.
