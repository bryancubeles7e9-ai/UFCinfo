# CageInfo — Inside the fight

**Carteleras, luchadores, rankings y Pick’em de UFC en un solo sitio, con resultados en directo el día de la velada.**

CageInfo nace de la perspectiva de un aficionado: consultar una cartelera, conocer a sus protagonistas y seguir a los luchadores favoritos sin buscar cada dato por separado. Es un proyecto personal e independiente, **sin relación con UFC** ni con ninguna otra organización.

**[Entrar en CageInfo](https://ufcinfo.onrender.com)** · Estreno en **cageinfo.com** el **15 de enero de 2027** (hasta entonces, esa dirección muestra una cuenta atrás).

Disponible en **español, inglés y catalán**, con unidades métricas o estadounidenses, tema claro u oscuro, y diseño pensado primero para el móvil. Se puede **instalar como aplicación** desde el navegador.

---

## Índice

- [Qué puedes hacer](#qué-puedes-hacer)
- [El día de la velada](#el-día-de-la-velada)
- [Cómo empezar](#cómo-empezar)
- [Cuentas, sin spoilers y privacidad](#cuentas-sin-spoilers-y-privacidad)
- [Pick’em](#pickem)
- [Peleas completas en vídeo](#peleas-completas-en-vídeo)
- [De dónde salen los datos y cuándo se actualizan](#de-dónde-salen-los-datos-y-cuándo-se-actualizan)
- [Cómo está montado](#cómo-está-montado)
- [El robot de resultados en directo](#el-robot-de-resultados-en-directo)
- [Vigilancia, avisos y copias de seguridad](#vigilancia-avisos-y-copias-de-seguridad)
- [Cómo se trabaja en el proyecto](#cómo-se-trabaja-en-el-proyecto)
- [Estado de validación](#estado-de-validación)
- [Límites conocidos](#límites-conocidos)
- [Hoja de ruta](#hoja-de-ruta)
- [Ejecutar en local](#ejecutar-en-local)
- [Organización del repositorio](#organización-del-repositorio)
- [Más documentación](#más-documentación)

---

## Qué puedes hacer

| Sección | Qué encontrarás |
| --- | --- |
| **Inicio** | Una portada **«Para ti»**: el cartel de la próxima velada con cuenta atrás; el próximo combate de quien sigues; **Lo que te has perdido** desde tu última visita (sin desvelar ganadores); el estado de tu Pick’em; la **pelea del día** en vídeo y **Prepárate**, con la última pelea de quienes pelean en la próxima velada. Todo se calcula en tu navegador. |
| **Carteleras** | Eventos numerados, Fight Night y especiales: próximos combates, resultados, franjas horarias estimadas por pelea, filtros combinables (incluido «Mi esquina»), enlaces para compartir cada combate y, en las veladas pasadas, la **pelea completa en vídeo** si UFC la ha publicado. Un selector de temporada abre las carteleras completas de **2023, 2024 y 2025**. |
| **Luchadores** | Catálogo de más de 700 luchadores con foto, récord, datos físicos, guardia, formación marcial y estadísticas oficiales. Lista o tarjetas, búsqueda y filtros (Todos, Siguiendo, Campeones, Leyendas). Cada perfil tiene **Resumen, Estadísticas, Historial y Vídeos**, con fuentes y fechas de consulta. **Leyendas** reúne 47 luchadores retirados del Salón de la Fama y de la selección de CageInfo. |
| **Rankings** | Top 15 de las 11 divisiones y las dos listas libra por libra, con el campeón aparte y los últimos cambios. |
| **Fight Lab** | Comparación de dos luchadores: perfil, trayectoria y estadísticas de golpeo, derribos y finalizaciones. |
| **Pick’em** | Pronósticos para la próxima velada (ganador o método exacto), cuenta atrás hasta el cierre y ranking por puntos. |
| **Rumores** | Posibles combates publicados por fuentes seleccionadas, agrupados por pelea y con su origen. **La búsqueda está en pausa**; se muestran los ya recopilados. |
| **Mi esquina** | Tus luchadores seguidos: próximos combates, posición en los rankings, resultados recientes y sus peleas en vídeo. Puedes añadir una velada a tu calendario. |

Las animaciones (entrada de la portada, cuenta atrás, resultados que se revelan, puntos del Pick’em que se suman…) respetan la opción **«reducir movimiento»** del dispositivo y no se repiten en las actualizaciones automáticas.

## El día de la velada

Desde tres horas antes de la primera pelea:

- **Barra «HOY / EN DIRECTO»** en Inicio: cuenta atrás y, durante la velada, la pelea en curso, la siguiente y cuántas faltan para el estelar. Nunca muestra un ganador.
- **Resultados en directo:** un [robot](#el-robot-de-resultados-en-directo) lee la página oficial de la velada en UFC.com y envía cada resultado en cuanto aparece. La web los muestra sin recargar (respetando «Sin spoilers»). Si UFC tarda en confirmarlos, salen como **«Provisional»** hasta que llegan los oficiales.
- **Horarios en tu hora local** para cada bloque (principal, preliminares y previas) y una **franja estimada** por pelea.
- **Dónde verla:** la emisora oficial según tu país.
- **Añadir al calendario:** Google Calendar o archivo `.ics`.

Los resultados en directo no puntúan en el Pick’em: la puntuación usa los resultados oficiales al terminar la velada.

## Cómo empezar

1. Entra en **Carteleras** y abre la próxima velada. Salta a **Principal**, **Preliminares** o **Previas**.
2. En **Luchadores**, busca a tus favoritos y pulsa **Seguir**.
3. Mira **Mi esquina** para ver sus próximos combates y resultados.
4. Haz tus pronósticos en **Pick’em**; para entrar en el ranking, inicia sesión y guarda antes del cierre.
5. Usa **Fight Lab** para comparar a dos luchadores.

## Cuentas, sin spoilers y privacidad

- **Sin cuenta** puedes usar toda la web; lo que sigues se guarda en tu navegador.
- **Con cuenta** (usuario y contraseña, o **Continuar con Google**), lo que sigues y tus picks se guardan en el servidor y los recuperas en cualquier dispositivo. Con el email confirmado puedes recuperar la contraseña. Detalles en [cuentas](docs/CUENTAS.md).
- **Modo sin spoilers:** activo al entrar. Oculta los resultados en Carteleras, Mi esquina e Historial; puedes revelarlos uno a uno. Las fichas, récords y rankings sí reflejan los resultados publicados.
- **Privacidad:** política y aviso legal en **/privacidad**. Cada usuario puede descargar sus datos o borrar su cuenta desde «Tu cuenta». El reproductor de YouTube solo se carga al pulsar el botón. Las visitas se cuentan sin cookies y sin guardar direcciones.

## Pick’em

- Solo se juega la **próxima velada**. Al terminar (o 12 horas después de su hora principal), se abre la siguiente.
- **Puntos:** acertar el ganador, **100**; ganador y método exactos (KO/TKO, sumisión o decisión), **350**. Fallar suma 0. Empates, *no contest* y cancelaciones son neutrales.
- **Cierre:** al empezar el primer bloque oficial (sin horarios completos, cuatro horas antes de la principal). Lo controla el reloj del servidor.
- **Ranking:** general, por velada y de la última velada, con tu posición aunque no estés en la página visible. Los usuarios empatados comparten puesto.
- **Invitados:** pueden preparar picks en su navegador y guardarlos al iniciar sesión antes del cierre.
- Es un juego de pronósticos **sin apuestas ni premios**.

## Peleas completas en vídeo

CageInfo enlaza solo, cada día, las peleas completas de los canales oficiales de UFC en YouTube (**UFC**, **UFC Español**, **UFC Brasil** y **UFC Eurasia**) y los **resúmenes de Eurosport España**. Los resúmenes de la última velada aparecen pocos minutos después de publicarse.

- Aparecen bajo cada combate («▶ Ver pelea completa», «▶ Ver resumen»), en la pestaña **Vídeos** de cada luchador y en Mi esquina.
- Solo se enlaza un vídeo si los dos nombres del título son los del combate, la pelea ya se celebró y la duración encaja. Ante la duda, no se enlaza.
- A 12 de diciembre de 2026 hay **más de 770 vídeos**: unas 680 peleas completas y casi 100 resúmenes.

## De dónde salen los datos y cuándo se actualizan

La web sirve copias de los datos que actualizan tareas automáticas: **abrir una ficha no consulta a ningún proveedor**.

| Información | Fuente |
| --- | --- |
| Eventos, carteleras, horarios por bloque y carteles | Páginas públicas de UFC.com |
| Resultados oficiales | UFC.com (si su página tarda en incluirlos, se leen con un navegador automático) |
| Resultados en directo | El robot de resultados, desde la página de la velada en UFC.com |
| Rankings, récords, estadísticas y fotos | UFC.com (perfiles oficiales) |
| Temporadas 2023–2025 | Importadas de UFC.com |
| Vídeos | API de YouTube (canales oficiales de UFC y Eurosport España) |
| Guardias y bases marciales | UFC, UFC Stats y otras fuentes enlazadas |
| Rumores | TwitterAPI.io (en pausa) |

Cada dato muestra su fuente y su **fecha de consulta** (cuándo se revisó, no cuándo cambió en la fuente). Lo que no está documentado aparece como «No indicado»: **no se inventan datos**.

**Calendario** (hora de España):

| Proceso | Cuándo |
| --- | --- |
| Carteleras, horarios, resultados, rankings, fotos, perfiles nuevos, récords y estadísticas | Cada día a las **08:00 y 14:00** |
| Reintento tras una velada (solo si falta algo) | **10:10 y 12:10** |
| Vídeos | Cada día por la mañana |
| Resúmenes de Eurosport de la última velada | Cada 5 minutos durante 4 días tras la velada |
| La web vuelve a leer los datos publicados | Al abrir la página y cada ~5 minutos |

**cron-job.org** lanza las tareas a su hora (la programación propia de GitHub llega a retrasarse horas) y GitHub queda como respaldo. Si una fuente falla, se conserva su última copia válida. Una pelea que desaparece sin explicación no se borra hasta confirmarlo dos veces; una respuesta vacía nunca borra una cartelera; un récord que baja de golpe se marca para revisión. Detalles: [horarios de automatización](docs/AUTOMATION_SCHEDULE.md), [cambios de cartelera](docs/CARD_CHANGES.md), [récords](docs/FIGHTER_RECORDS.md) y [datos](docs/DATOS.md).

## Cómo está montado

```
                    GitHub (código y datos)
                              │  cada cambio pasa las pruebas
          ┌───────────────────┼─────────────────────────┐
          ▼                   ▼                         ▼
   rama main            rama main                rama de trabajo
          │                   │                         │
  Render · ufcinfo     Render · cageinfo        Render · cageinfo-pruebas
  web completa,        página «Muy pronto»      copia para probar cambios
  cuentas y Pick’em    con cuenta atrás         (gratis, datos de prueba,
  ufcinfo.onrender.com cageinfo.com             no indexada)
          ▲
          │ resultados en directo y avisos cada 5 min
  Robot en un servidor VPS (Ubuntu, servicio systemd)
```

| Pieza | Qué hace |
| --- | --- |
| **GitHub** | Guarda el código y los datos. Las automatizaciones (GitHub Actions) actualizan los datos y vigilan la web. |
| **Render · `ufcinfo`** | Servidor web en Python con base de datos SQLite en un disco persistente (cuentas, picks, robots, visitas). Publica la rama `main` cuando pasan las pruebas. |
| **Render · `cageinfo`** | Sitio estático gratuito con la página «Muy pronto» de cageinfo.com hasta el estreno. |
| **Render · `cageinfo-pruebas`** | Copia gratuita de la web completa que sigue la rama de trabajo, para ver los cambios antes de publicarlos. Se duerme sin visitas y sus datos se borran al reiniciar. |
| **Cloudflare** | Dominio cageinfo.com y su DNS. |
| **VPS** | Ejecuta el robot de resultados en directo de forma permanente. |
| **cron-job.org** | Lanza las actualizaciones de datos a su hora y comprueba la web cada 15 minutos. |

El día del estreno, cageinfo.com pasará a mostrar la web completa del servicio `ufcinfo` y la dirección antigua redirigirá a la nueva. Los pasos están en [publicación](docs/PUBLICACION.md).

## El robot de resultados en directo

UFC.com rellena los resultados de su página con JavaScript durante la velada, así que el servidor no puede leerlos directamente. Lo hace un **robot**: un programa que abre la página de la velada en un navegador oculto (Playwright y Chromium), lee los resultados cada 15 segundos y envía los cambios a la web.

- **Dónde funciona:** en un servidor VPS con Ubuntu, como servicio `ufcinfo-robot` de systemd: arranca con el servidor, se reinicia si falla y corre con un usuario sin privilegios. Se instala con `scripts/robot-vps-setup.sh`. También puede funcionar en un PC con Windows o como script de Tampermonkey.
- **Se actualiza solo** cuando la web tiene una versión nueva, nunca durante una velada.
- **Antes de cada velada** comprueba cada 2 horas que puede leer la página y cuántos combates ve.
- **Panel «Tus robots»** (en «Tu cuenta», solo para las cuentas de `LIVE_ADMINS`): estado, disponibilidad en 24 horas y 7 días, próxima velada, datos del servidor (memoria, disco, carga, versiones), registro y botones **«Comprobar UFC.com ahora»** y **«Reiniciar robot»**. También está en el panel de administrador.
- **Seguridad:** cada robot usa una clave propia (la web solo guarda su huella). Solo acepta resultados de veladas en su ventana del día.

Detalles técnicos en [publicación · modo en directo](docs/PUBLICACION.md#modo-en-directo-día-de-velada).

## Vigilancia, avisos y copias de seguridad

| Qué se vigila | Cómo avisa |
| --- | --- |
| **La web responde** (cada 5 minutos, tres intentos antes de darla por caída) | Incidencia en GitHub «web caída» con email; se cierra sola al volver |
| **Base de datos y disco** (cada 15 minutos) | Email de cron-job.org |
| **Hay un robot conectado durante la velada** (desde 3 horas antes hasta 5 horas después del inicio de la principal) | Incidencia en GitHub «robot desconectado» con email, que se cierra sola al volver; además, un email de la web |
| **Todo llegó tras la velada** (resultados, Pick’em, récords, resúmenes; 13 y 37 horas después) | Email si falta algo |
| **Automatizaciones de datos** (fallos seguidos, datos sin actualizar más de 30 horas) | Fallo en GitHub Actions con email |
| **Errores de los visitantes** en su navegador | Registros de Render y pestaña Errores del panel de administrador |

- **Panel de administrador** (`/admin`, solo para la cuenta `SITE_OWNER`): estado de los datos, copias, paradas del servidor, visitas, robots, usuarios y Pick’em, y errores. Arriba resume lo que necesita atención.
- **Copias de seguridad:** cada día, GitHub descarga una copia de la base de datos, la cifra (AES-256) y la guarda 90 días. Además, el servidor guarda en su disco las 7 últimas copias diarias. Cómo restaurar en [publicación](docs/PUBLICACION.md#copias-de-seguridad-de-cuentas-y-pickem).
- **Publicaciones seguras:** Render solo publica un cambio de código cuando pasan las pruebas. Mientras se reinicia, los visitantes ven una pantalla de «actualizando» y las peticiones de cuentas y Pick’em se reintentan solas.

## Cómo se trabaja en el proyecto

- **`main`** es lo que ve la gente: todo lo que llega ahí se publica.
- **La rama de trabajo** sirve para preparar cambios grandes sin tocar la web. Se ven en `cageinfo-pruebas` y pasan a `main` cuando están aprobados. Los arreglos urgentes van directos a `main`.
- **Antes de publicar** se pasan todas las pruebas: Python, JavaScript, paquete de la interfaz, índice de páginas compartidas, navegador en móvil y ordenador, y accesibilidad. En GitHub vuelven a pasarse antes de que Render publique.
- **No se publica durante una velada:** un despliegue reinicia la web unos segundos.
- **Claves y contraseñas** solo en la configuración de Render, de GitHub o del servidor; nunca en el código.

## Estado de validación

Revisado a **12 de diciembre de 2026**:

| Proceso | Estado |
| --- | --- |
| **Nuevos eventos y carteleras** | Validado (18/11/2026): las veladas nuevas se incorporan solas desde el calendario oficial. |
| **Perfiles de luchadores nuevos** | Validado (25/11/2026): se añaden solos desde UFC.com, sin duplicados. |
| **Vídeos de peleas** | Validado (28/11/2026) en los cinco canales. |
| **Resultados oficiales tras una velada** | Validado: si UFC.com tarda días en publicarlos, se leen con un navegador automático y mientras tanto se muestran los del robot como provisionales. |
| **Robot en el servidor VPS** | Instalado y leyendo UFC.com correctamente (11/12/2026). Primera velada en directo: **UFC 335** (13/12/2026). |
| **Aviso de robot desconectado en GitHub** | Probado sin velada en curso; primera velada real: UFC 335. |
| **Rumores** | Comprobados en uso; **en pausa** desde el 25/11/2026. Al reanudarlos, revisar la primera búsqueda y el saldo de TwitterAPI.io. |

Que una tarea termine sin errores no garantiza que la fuente ya haya publicado todo.

## Límites conocidos

- Los resultados en directo dependen de que UFC.com los muestre y de que el robot esté conectado; no hay seguimiento golpe a golpe.
- Las veladas futuras pueden estar incompletas, y un debutante sin ficha oficial aparece cuando UFC la publica.
- Algunas fichas tienen campos pendientes porque no hay datos documentados. UFC Stats bloquea las consultas automáticas, así que algunas estadísticas salen como «No indicado» hasta que UFC.com las publica.
- Las horas por pelea son estimaciones.
- Fight Lab compara datos publicados; no predice resultados.
- La publicidad (Google AdSense) está preparada pero **desactivada** ([cómo activarla](docs/ADSENSE.md)).

## Hoja de ruta

CageInfo aspira a ser una **comunidad internacional de aficionados a las MMA** y, cuando tenga público, a cubrir sus costes. Plazos orientativos ([detalle](docs/ROADMAP.md)):

1. **Base estable**: completada en noviembre de 2026.
2. **Lanzamiento público internacional** (diciembre de 2026 – febrero de 2027): hecho: direcciones propias por luchador, velada y ranking, mapa del sitio y datos para buscadores, privacidad, copias de seguridad, resultados en directo, dominio **cageinfo.com** y nueva imagen. Falta el estreno en cageinfo.com el **15 de enero de 2027** y el alta en Google Search Console.
3. **Aplicación instalable y notificaciones** (marzo – mayo de 2027): la instalación y el uso sin conexión ya funcionan; faltan los avisos de combates, cierre del Pick’em y resultados.
4. **Comunidad** (junio – agosto de 2027): ligas privadas de Pick’em, perfiles públicos opcionales y compartir pronósticos.
5. **Otras promotoras de MMA** (septiembre – noviembre de 2027).

## Ejecutar en local

Con Python 3.10 o posterior, desde la raíz del repositorio:

```bash
python3 server.py
```

Abre **http://127.0.0.1:8780**. El servidor no necesita paquetes adicionales; la base de datos local se crea en `.ufcinfo-data/accounts.sqlite3` y no se sube al repositorio. Abrir `index.html` con doble clic no basta, porque los módulos JavaScript necesitan un servidor.

La interfaz es **HTML, CSS y JavaScript** sin framework. El código de `assets/js` y `assets/css` se agrupa con `node scripts/build-bundle.mjs` (requiere esbuild) y hay que regenerarlo tras cada cambio. Otros comandos útiles:

| Comando | Para qué |
| --- | --- |
| `node scripts/build-share-index.mjs` | Regenera los títulos y fotos de las páginas compartidas |
| `node scripts/build-brand-images.mjs` | Regenera los iconos y la imagen para compartir (requiere Playwright) |
| `python3 scripts/build-coming-soon.py` | Genera la página «Muy pronto» de cageinfo.com |
| `python3 scripts/optimize-images.py` | Crea las copias WebP de fotos añadidas a mano (requiere Pillow) |
| `python3 -m unittest discover -s tests -p 'test_*.py'` | Pruebas de Python |

Para trabajar con los datos ya publicados no hacen falta claves de proveedores.

## Organización del repositorio

| Ruta | Contenido |
| --- | --- |
| `index.html`, `assets/css/`, `assets/js/` | Interfaz: estructura, estilos, vistas e interacciones (`app.bundle.js` y `app.css` son el paquete generado). |
| `assets/data/` | Datos publicados: eventos, archivo 2023–2025, historial de combates, rankings, récords, fotos, vídeos y rumores. |
| `assets/images/` | Logotipo, iconos, carteles y fotografías. |
| `server.py` | Servidor web y API: cuentas, seguimiento, Pick’em, robots, páginas compartidas y salud. |
| `pickem.py` | Pronósticos, cierre y puntuación. |
| `live_results.py` | Resultados durante la velada y resultados provisionales. |
| `robot_script.py` | Robots de resultados (Tampermonkey y PC/servidor). |
| `robot_watch.py` | Aviso si no hay robot conectado durante una velada. |
| `card_followup.py` | Revisión de que todo llegó después de cada velada. |
| `recent_summaries.py` | Resúmenes de Eurosport de la última velada en minutos. |
| `admin_panel.py`, `admin.html` | Panel de administrador. |
| `coming-soon.html` | Página «Muy pronto» de cageinfo.com. |
| `scripts/` | Sincronizaciones, importadores, instalador del robot en el VPS y generadores. |
| `.github/workflows/` | Automatizaciones y vigilancia. |
| `tests/` | Pruebas de datos, servidor, interfaz, navegador y accesibilidad. |
| `docs/` | Guías técnicas y decisiones. |
| `render.yaml` | Configuración del servicio en Render. |

## Más documentación

[Publicación y producción](docs/PUBLICACION.md) · [Estreno en cageinfo.com](docs/ESTRENO.md) · [Cuentas](docs/CUENTAS.md) · [Datos y procedencia](docs/DATOS.md) · [APIs](docs/API.md) · [Récords y estadísticas](docs/FIGHTER_RECORDS.md) · [Horarios de las carteleras](docs/EVENT_TIMES.md) · [Horarios de automatización](docs/AUTOMATION_SCHEDULE.md) · [Alertas](docs/DATA_ALERTS.md) · [Rumores](docs/RUMORES.md) · [Leyendas](docs/LEGENDS.md) · [Hoja de ruta](docs/ROADMAP.md)

¿Has visto un dato incorrecto o un fallo? [Abre una incidencia](https://github.com/bc-builds/CAGEinfo/issues) indicando la sección, el luchador o la velada y, si puedes, una fuente o cómo reproducirlo.
