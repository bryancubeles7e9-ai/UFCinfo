# CageInfo — Inside the fight

**Una web para seguir UFC y reunir en un mismo lugar sus eventos, luchadores, rankings y posibles próximos combates.**

CageInfo nace de la perspectiva de un aficionado: consultar una cartelera, conocer mejor a sus protagonistas y seguir a los luchadores favoritos sin tener que buscar cada dato por separado. Es un proyecto personal e independiente, sin afiliación oficial con UFC.

**[Entrar en CageInfo](https://ufcinfo.onrender.com)**

La portada destaca la próxima estelar con imágenes, cuenta atrás y accesos a Carteleras y Pick’em, y resume la web en cuatro cifras destacadas. Los carteles se funden con su fondo sin franjas, las tarjetas de veladas y luchadores se elevan al pasar el ratón (los campeones actuales con un borde dorado) y los datos de la fuente de Carteleras quedan en un desplegable. El diseño comparte tipografía, espacios y tarjetas entre secciones, con modos claro y oscuro y navegación adaptada a móvil y ordenador. Los carteles mantienen su proporción y utilizan un fondo integrado cuando sobra espacio.

## Qué puedes hacer

| Sección | Qué encontrarás |
| --- | --- |
| **Inicio** | Una portada **«Para ti»** que cambia con cada visitante: el cartel grande de la próxima velada sigue arriba y, si alguien que sigues pelea pronto, su combate aparece justo debajo con cuenta atrás; **Lo que te has perdido** desde tu última visita (resultados de tus luchadores sin desvelar el ganador, vídeos nuevos y veladas anunciadas); el estado de **tu Pick’em**; la **pelea del día** en vídeo (de tus luchadores si los hay) y **Prepárate**, con la última pelea en vídeo de quienes pelean en la próxima velada. Quien aún no sigue a nadie puede elegir favoritos allí mismo («Hazlo tuyo»). Todo se calcula en el navegador; la última visita se guarda solo en ese navegador. |
| **Carteleras** | Eventos numerados, Fight Night y especiales, con próximos combates, resultados disponibles, franjas estimadas por pelea y cuenta atrás. Un selector de **temporada** abre también las carteleras completas de **2025, 2024 y 2023**. Incluye filtros combinables, «Mi esquina», accesos entre bloques, enlaces para compartir cada combate y, en las veladas pasadas, la **pelea completa en vídeo** cuando UFC la ha publicado. |
| **Luchadores** | Un catálogo con participantes de veladas recientes y próximas, con fotografías, récords, datos físicos, guardia, formación marcial y estadísticas documentadas. Puedes elegir entre lista compacta y tarjetas, buscar y filtrar por Todos, Siguiendo, Campeones o Leyendas. Los perfiles se organizan en **Resumen, Estadísticas, Historial y Vídeos**, con fuentes y fechas de consulta. El resumen muestra la **forma reciente** (últimos combates y racha). El historial reúne los combates de las carteleras disponibles desde 2023; no representa necesariamente toda la carrera. La pestaña Vídeos lista sus peleas completas en los canales oficiales de UFC. En **Leyendas** está el Salón de leyendas: 47 luchadores retirados del Salón de la Fama de UFC y de la selección de CageInfo, con fotos oficiales, ala y año de ingreso, cinturones históricos, una nota sobre su trayectoria en tres idiomas y filtros por ala (ver `docs/LEGENDS.md`). |
| **Rankings** | El top 15 de las 11 divisiones y las dos listas libra por libra, con el campeón separado cuando corresponde y acceso a los perfiles. |
| **Fight Lab** | Comparación de dos luchadores: perfil, trayectoria y estadísticas de golpeo, derribos y finalizaciones. |
| **Pick’em** | Pronósticos para la próxima velada, con victoria general o método exacto, cuenta atrás, resultados personales y ranking por puntos con el nombre de tu cuenta. |
| **Rumores** | Publicaciones de fuentes seleccionadas sobre posibles combates, agrupadas por pelea y con atribución a su origen. |
| **Mi esquina** | Tus luchadores seguidos, sus próximos combates anunciados, posiciones en los rankings, resultados recientes disponibles y **Vídeos de tus luchadores** (sus peleas completas desde 2023). Puedes fijar un próximo combate y descargar su velada en formato calendario `.ics`. |

La interfaz está disponible en **español, inglés y catalán** (al entrar por primera vez se elige según el idioma del navegador y el selector lo cambia), con **unidades métricas o estadounidenses** (cm/kg o pies, pulgadas y libras) como opción global junto al idioma. Tiene tema claro y oscuro y se adapta a móvil y ordenador. En el móvil, una barra inferior da acceso directo a Inicio, Carteleras, Pick’em y Luchadores, con «Más» para el resto del menú; los filtros de Carteleras se deslizan en una sola línea.

## Cómo empezar

1. Entra en **Carteleras** para consultar la próxima velada o un evento finalizado. Dentro de la cartelera, salta a **Principal**, **Preliminares** o **Previas**, según los bloques disponibles.
2. Abre **Luchadores**, busca a tus favoritos y pulsa el corazón o **Seguir luchador**.
3. Visita **Mi esquina** para reunir sus próximos combates y resultados. Si sigues a ambos rivales, la pelea aparece una sola vez.
4. Prepara tus pronósticos en **Pick’em**. Para participar en el ranking, inicia sesión y guarda antes de que termine la cuenta atrás.
5. Usa **Fight Lab** cuando quieras comparar las cifras disponibles de dos atletas.

No necesitas una cuenta para explorar la web. Como invitado, tu seguimiento se guarda en ese navegador. Puedes crear una cuenta con usuario y contraseña o **con Google** («Continuar con Google»: la primera vez eliges tu nombre de usuario; las cuentas con contraseña pueden vincular Google desde «Tu cuenta»). Desde «Tu cuenta» también puedes añadir y confirmar tu email; con él, **«¿Has olvidado tu contraseña?»** te envía un enlace para elegir una nueva (los emails salen de una cuenta de Gmail de CageInfo; detalles en [cuentas](docs/CUENTAS.md)). Con una cuenta, la lista de luchadores seguidos se guarda en el servidor y puedes recuperarla desde otros dispositivos. También puedes exportar e importar una copia del seguimiento.

El **modo sin spoilers** está activo al entrar y se reactiva al recargar. Oculta los resultados de combates en Carteleras, Mi esquina y el Historial del perfil; puedes revelarlos individualmente o desactivar el modo. Las listas de vídeos no muestran resultados. Las fichas, los récords y los rankings mantienen sus datos publicados, por lo que pueden reflejar el desenlace de un evento.

## Carteleras para seguir y compartir

- **Filtro «Mi esquina»:** muestra solo las veladas donde participa un luchador al que sigues. Se combina con Próximos, Finalizados, tipo de evento y búsqueda. La lista se actualiza al cambiar tu seguimiento. Si todavía no sigues a nadie, ofrece acceso a Luchadores.
- **Combates de tus favoritos:** un corazón, el texto «Sigues a» y un borde naranja suave destacan sus peleas en Carteleras y Pick’em. En los resultados de Pick’em se conservan los bordes que indican acierto, fallo o resultado neutral.
- **Accesos a los bloques:** Principal, Preliminares y Previas permanecen visibles al desplazarte dentro de la cartelera. Solo aparecen los bloques que contienen combates.
- **Compartir combate:** copia un enlace que abre la velada y lleva hasta esa pelea, destacándola. Identifica a los participantes dentro del evento, por lo que admite cambios de orden, de bloque y de esquina. Si cambia un rival o desaparece la pelea, muestra un aviso y abre la cartelera disponible; si ya no está la velada, avisa de que no figura en los datos actuales. Si el navegador bloquea el portapapeles, muestra el enlace para copiarlo manualmente.

Al abrir una cartelera, los combates entran de forma escalonada. Las tarjetas se desvanecen y se recolocan al cambiar los filtros, y una pelea abierta mediante un enlace compartido recibe **dos pulsos suaves**. Estos efectos están disponibles en **móvil y PC**, con desplazamientos y tiempos ligeramente mayores en escritorio para que se aprecien en pantallas grandes. Respetan la preferencia del dispositivo de **reducir movimiento** y no se repiten en las actualizaciones automáticas de datos. Las acciones también tienen respuesta visual: rebote al elegir un pick, un check tras confirmar el guardado en el servidor, cambio temporal del icono al copiar un enlace y resaltado del título al saltar entre bloques. Al entrar en Inicio, el cartel de la próxima estelar aparece con los luchadores deslizándose desde sus esquinas y el «VS» cayendo con un pequeño golpe. En la cuenta atrás, los días, horas o minutos que cambian giran como un marcador. En **Rankings**, al abrir la sección o cambiar de división, las filas entran en orden y el campeón recibe un destello dorado. En **Pick’em**, el resumen de resultados cuenta tus puntos desde cero, cada combate puntuado se revela en verde, rojo o gris al llegar a él con un «+100» o «+350» flotando en los aciertos, «Ver mi posición en la tabla» desplaza la página hasta tu fila y la ilumina, y en el último minuto antes del cierre la cuenta atrás late en rojo. En **Rumores**, las publicaciones que no estaban en tu última visita entran deslizándose con un borde naranja y una etiqueta «NUEVO» que brilla una vez; se recuerdan en ese navegador y la primera visita no marca nada. Al abrir el perfil de un luchador, su récord, altura y alcance cuentan desde cero hasta su valor, y lo mismo ocurre con las cifras al entrar en **Estadísticas**; las actualizaciones automáticas no repiten el conteo. Fight Lab anima sus barras de porcentaje al cambiar la comparación; los filtros muestran un indicador naranja deslizante y el catálogo suaviza el cambio entre lista y tarjetas. Al pulsar «Mostrar resultado», una cortina breve descubre solo el contenido solicitado; el ganador se ilumina y su rival queda atenuado (con el modo sin spoilers, nada se marca hasta revelarlo). En el combate estelar, cada luchador entra desde su esquina y el «VS» cae entre ambos, y las veladas en curso muestran un punto rojo que late junto a «EN CURSO».

## Peleas completas en vídeo

UFC publica en YouTube muchas peleas completas. CageInfo las encuentra y las enlaza sola cada día en sus cuatro canales oficiales: **UFC** (inglés), **UFC Español**, **UFC Brasil** (portugués) y **UFC Eurasia** (ruso). Además enlaza los **resúmenes de Eurosport España**, que emite UFC en España.

- **Dónde aparecen:** bajo cada combate con vídeo, un desplegable discreto «▶ Ver pelea completa» y, aparte, «▶ Ver resumen» cuando Eurosport tiene su resumen; una marca «▶ N combates en vídeo» en las carteleras que los tienen, la pestaña **Vídeos** de cada luchador y **Vídeos de tus luchadores** en Mi esquina.
- **Idioma:** si hay varias versiones, primero la del idioma del visitante y botones para cambiar de comentario.
- **Fiabilidad:** solo se enlaza un vídeo cuando los dos nombres del título son los luchadores del combate, la pelea ya se había celebrado y la duración del vídeo encaja con la de la pelea; en las revanchas decide el número del título («… 2»). Un resumen se enlaza a la velada de las dos semanas anteriores a su publicación. Ante la duda no se enlaza. Los vídeos que UFC retira desaparecen solos.
- **Privacidad:** el reproductor (`youtube-nocookie.com`) solo se carga al pulsar el botón; cerrar el desplegable detiene el vídeo.

A 28 de noviembre de 2026 hay **533 vídeos de 351 combates**: 439 peleas completas y 94 resúmenes. Detalles técnicos y diagnóstico en [publicación](docs/PUBLICACION.md).

## Pick’em y ranking por puntos

Solo se admiten pronósticos para el **próximo evento**; el servidor rechaza los de veladas posteriores y el historial queda en modo consulta. Al finalizar la velada actual (o transcurrir 12 horas desde su hora principal si sigue pendiente), se habilita la siguiente. Elige un ganador y una opción de victoria por combate en **Pick’em**, con una pelea por fila, foto, récord y nacionalidad. Como invitado puedes preparar picks en este navegador. Para competir, inicia sesión y pulsa **Guardar pronósticos**. Las elecciones de invitado se pueden recuperar explícitamente antes del cierre; no se importan automáticamente ni se aceptan después de cerrar.

- **Cuenta atrás:** tiempo hasta el cierre, actualizado cada segundo con la referencia del servidor. Al llegar a cero se bloquean las elecciones; el servidor valida también el plazo al guardar.
- **Puntuación:** victoria general acertada, **100 puntos**; ganador y método exactos (**KO/TKO, sumisión o decisión**), **350 puntos en total**. Una única opción por combate. Si falla el ganador o el método elegido, suma 0. Empates, no contest y cancelaciones son neutrales y no cuentan como acierto ni error. Los picks antiguos se conservan como victorias generales. Si falta un método oficial necesario para resolver un pick, queda pendiente.
- **Ranking histórico, de la velada seleccionada y de la pasada:** suma de los puntos de las veladas finalizadas. También hay clasificación por evento. Se muestran veladas jugadas, aciertos y eventos pendientes; no hay mínimo de participación. Los usuarios con los mismos puntos comparten posición. Los participantes sin resultados aparecen pendientes, sin posición. Tu posición, puntos, aciertos y veladas aparecen en un resumen personal, aunque tu fila esté en otra página. Puedes localizarla con «Ver mi posición en la tabla»; la identificación procede de la sesión, no del nombre público.
- **Cierre:** validado por el reloj del servidor al inicio del primer bloque oficial; sin horarios completos, cuatro horas antes de la principal. Una vez cerrada, la velada no se reabre automáticamente. Los cambios de rival previos al cierre requieren revisar y guardar los picks; reemplazos posteriores quedan fuera de la puntuación.
- **Resultados:** resumen de puntos, aciertos, fallos y pendientes en las veladas en las que participaste. Los picks acertados se marcan en verde, los fallados en rojo y los empates, anulados o descalificaciones en gris. La puntuación propia es provisional mientras falten resultados. Solo se incorpora al ranking cuando el evento está finalizado y todos sus combates válidos están resueltos. Cada lectura recalcula desde los resultados publicados, sin llamadas a proveedores externos ni sumar puntos dos veces. Las correcciones de resultados se reflejan mientras el evento siga presente en el feed.
- **Persistencia:** tablas `pickem_profiles`, `pickem_events` y `pickem_entries` en la misma SQLite persistente de las cuentas. Conservan el historial cuando el feed cambia de año; las copias de seguridad deben incluir esa base. El ranking muestra el nombre de usuario de la cuenta, sin alias adicional. Las cuentas antiguas que acceden con correo conservan un nombre público seguro para no exponer su dirección. Los picks de otros usuarios no se publican.
- **Concurrencia:** control de versión por usuario/velada, sesión y CSRF obligatorios al guardar. Si otro dispositivo guardó antes, se rechaza la versión antigua. «Recargar pronósticos guardados» descarta el borrador y recupera lo guardado en la cuenta.

Es un juego de pronósticos sin apuestas ni premios. No utiliza cuotas ni APIs adicionales. Los resultados se actualizan al ritmo de las automatizaciones de datos existentes, no en directo.

## De dónde salen los datos

La web combina un catálogo de perfiles con copias de datos que actualizan tareas automáticas. Cada visita consulta esas copias: **abrir una ficha no lanza una nueva consulta de pago al proveedor**.

| Información | Fuente y funcionamiento |
| --- | --- |
| **Temporadas anteriores** | Las carteleras completas de **2023, 2024 y 2025** (eventos numerados, Fight Night y especiales, con resultados y carteles) se importaron de UFC.com y quedan en un archivo que la web carga al elegir la temporada. Alimentan también el historial de cada luchador y su forma reciente. |
| **Vídeos de peleas** | API de YouTube (clave gratuita) sobre los canales oficiales de UFC y el de Eurosport España; véase [Peleas completas en vídeo](#peleas-completas-en-vídeo). |
| **Eventos y resultados** | El calendario y las fichas públicas de UFC.com descubren las próximas veladas y actualizan sus cruces y carteles; el historial disponible se conserva. Una comprobación adicional en UFC.com verifica los resultados recientes. Incluye cartelera principal, preliminares y preliminares previas cuando están publicadas. No utiliza APIs de pago. |
| **Horarios de las veladas** | Las páginas públicas de UFC proporcionan los inicios oficiales de los bloques de todas las próximas veladas del calendario oficial. Cada combate muestra una franja estimada, claramente identificada. |
| **Rankings** | Se consultan las clasificaciones publicadas en UFC.com. |
| **Récords y estadísticas** | Se consultan los perfiles oficiales de UFC de los luchadores registrados que participan en los combates seleccionados. |
| **Campeones y fotografías** | Los títulos absolutos actuales se sincronizan con los rankings válidos. Se revisan las fotografías y se conservan variantes para campeón y no campeón cuando están disponibles. El BMF tiene una gestión separada. |
| **Guardias y bases marciales** | Datos documentados de UFC, UFC Stats y otras fuentes enlazadas. Su cobertura depende de la información disponible y no todos estos campos se revisan automáticamente. |
| **Rumores** | TwitterAPI.io busca publicaciones de una lista de cuentas seleccionadas. Después se aplican filtros y comprobaciones con las carteleras oficiales. |

Las fichas y los feeds incluyen fuentes y fechas de consulta cuando están disponibles. **La fecha de consulta indica cuándo se revisó la fuente, no cuándo esta modificó sus datos.**

El panel **Estado de los datos** es una herramienta para el propietario: no se muestra a los visitantes y se activa en un navegador abriendo la web con `?estado` (`?estado=off` lo oculta). Distingue el último intento conocido, la última sincronización sin incidencias y los elementos pendientes. Una consulta fallida conserva la fecha de la última sincronización correcta registrada. Las carteleras y la verificación de resultados oficiales se muestran por separado. Las automatizaciones disponen además de una [simulación de velada y pruebas sin consultar APIs](docs/DATA_VALIDATION.md).

## Horarios oficiales y estimaciones por pelea

Las horas se muestran en la **zona horaria del dispositivo**, con su fecha local y el cambio de horario de verano o invierno.

- **Inicio de bloque:** se utiliza la hora oficial publicada por UFC para la principal, las preliminares y las previas cuando está disponible y corresponde a la fecha del evento.
- **Hora de cada pelea:** aparece como **«Franja estimada»**. El cálculo reserva 30 minutos por combate de tres asaltos y 50 por uno confirmado a cinco, con margen mayor hacia el final. Las preliminares se ajustan al bloque disponible. Si no hay duración confirmada, se usan 30 minutos. Son estimaciones previas, no un seguimiento en directo.
- **Información incompleta:** si falta una hora oficial, se estiman las preliminares dos horas antes y las previas cuatro horas antes de la principal. Si falta el orden de la cartelera, se muestra **«Horario por confirmar»**.

Los horarios antiguos se ignoran si cambia la fecha del evento. Más detalles en [Horarios de las carteleras](docs/EVENT_TIMES.md).

## Cuándo se actualiza

Los horarios se interpretan en **Europe/Madrid**, con el cambio de hora de verano e invierno.

| Proceso | Programación habitual | Disparador |
| --- | --- | --- |
| Carteleras, horarios oficiales por bloque, resultados, rankings, fotografías, perfiles nuevos, récords y estadísticas | Cada día a las **08:00 y 14:00**. | cron-job.org, con la programación de GitHub como respaldo |
| Reintento condicional tras una velada | **10:10 y 12:10**, para eventos de las últimas 48 horas con resultados o perfiles pendientes. Si todo está al día, no consulta fuentes. | cron-job.org, con respaldo de GitHub entre las 10:00 y las 14:00 |
| Vigilancia de automatizaciones | **09:45 y 15:45**, además de cada tres horas en GitHub. | cron-job.org y GitHub |
| Comprobación de la web y de la base de datos | Cada **15 minutos**, con aviso por email si falla. | cron-job.org |
| Vídeos de peleas completas y resúmenes | Cada día a las **07:37** (08:37 en horario de verano); un retraso de GitHub solo aplaza los vídeos nuevos. | Programación de GitHub |
| Búsqueda de rumores | **En pausa** (véase [Cómo se tratan los rumores](#cómo-se-tratan-los-rumores)). La retirada de rumores confirmados por UFC.com sigue activa. | — |
| Lectura de las copias publicadas desde la web | Al abrir la página y aproximadamente cada **cinco minutos** para los principales feeds. | Navegador |

**cron-job.org es el disparador principal** porque la programación propia de GitHub llega a retrasarse horas o a saltarse ejecuciones en este repositorio. Sus tareas lanzan los workflows con un token de GitHub limitado al permiso de Actions de este repositorio y envían un email si una ejecución falla; cuando el token caduca, las tareas fallan con «401» y hay que renovarlo en todas ellas (véase [Horarios de automatización](docs/AUTOMATION_SCHEDULE.md)). La programación de GitHub sigue activa como respaldo y nunca se solapa con una ejecución en curso.

La actualización principal lee el calendario y las fichas públicas de UFC.com para descubrir nuevas veladas, actualizar cruces, guardar los horarios oficiales por bloque y descargar los carteles oficiales, sin APIs de pago. Si el cartel todavía no está disponible, conserva el anterior o indica que está pendiente. Al terminar el ciclo principal, se guardan en un solo commit las carteleras, los resultados, las fotos, los rankings, los perfiles y el estado de cada consulta. Si una fuente falla, se conserva su última copia válida y se publican las demás. Render despliega la versión conjunta. También existen ejecuciones manuales y disparadores por determinados cambios de código; los rumores cuentan con comprobaciones de respaldo que evitan repetir la búsqueda de pago dentro de la misma hora.

Después de actualizar las carteleras y los rankings, se incorporan automáticamente los perfiles que faltan de los participantes de próximas veladas, de los eventos recientes y de los luchadores clasificados, usando su ficha oficial de UFC.com enlazada desde la cartelera o desde los rankings. Si un debutante aún no tiene ficha o no se puede verificar, aparece un aviso en GitHub Actions y se reintenta en cada actualización.

El proceso revisa récords y estadísticas de los luchadores seleccionados con resultados en eventos completados de los últimos 14 días. Repite las comprobaciones aunque el récord no haya cambiado para poder recoger estadísticas publicadas más tarde. **No se consulta todo el catálogo en cada ejecución.**

Las carteleras también gestionan cancelaciones explícitas, sustituciones y cambios de fecha. Una pelea que desaparece sin explicación se conserva hasta confirmar su ausencia en dos respuestas comparables separadas por al menos una hora. Las respuestas vacías o con una pérdida masiva de combates no borran la cartelera. Los eventos cancelados o aplazados se conservan en el archivo de datos, pero salen de las vistas activas. Véase [Gestión de cambios de cartelera](docs/CARD_CHANGES.md) para los límites y el registro de cambios.

La sincronización conserva el perfil anterior si una fuente reduce victorias, derrotas, empates o totales de finalizaciones, o reinicia todas las estadísticas principales a cero. Contrasta el récord tanto con la última copia guardada como con el catálogo. Las incidencias quedan registradas en `profileReview` dentro de `assets/data/fighter-records.json` y se reintentan en las siguientes ejecuciones. Las correcciones oficiales que reduzcan un total requieren revisión manual, con ayuda de `scripts/probe-ufc-profiles.py` (véase [récords y estadísticas](docs/FIGHTER_RECORDS.md)). Si UFC.com publica el récord pero no las estadísticas de combate, la sincronización intenta completarlas con UFC Stats cuando nombre y récord coinciden; hoy UFC Stats bloquea las consultas automáticas, así que esas estadísticas quedan como «No indicado» hasta que UFC.com las publique. Las medias y porcentajes sí pueden bajar después de una pelea; si faltan estadísticas, se conservan las anteriores y su fecha de consulta.

El reintento puede arrancar desde las 10:00 hasta antes de las 14:00: cron-job.org lo lanza a las 10:10 y a las 12:10, y GitHub Actions ofrece oportunidades de respaldo cada hora. Comprueba si quedan resultados, participantes o perfiles pendientes, con un registro diario para evitar duplicados. Si todo está al día, no consulta fuentes. Véase [Actualización de eventos y perfiles](docs/EVENT_REFRESH.md).

Los horarios son de inicio previsto: la ejecución, la publicación y la disponibilidad de los datos en la fuente pueden introducir retrasos. Puedes consultar el detalle técnico en [Horarios de automatización](docs/AUTOMATION_SCHEDULE.md).

## Alertas y comprobaciones

El workflow **Vigilar automatizaciones CageInfo** revisa los archivos publicados y el historial de GitHub Actions. Señala dos fallos consecutivos, datos sin una sincronización verificable durante más de 30 horas, pendientes continuos durante más de 48 horas y, si la búsqueda de rumores está activa, más de tres horas sin buscar (en pausa solo es un aviso). Cuenta como ejecutada cada franja de las 08:00 y 14:00 tanto si la lanzó cron-job.org como la programación de GitHub.

Además:

- **Email de cron-job.org** cuando una tarea falla, por ejemplo por un token de GitHub caducado.
- **Comprobación de la web cada 15 minutos** en `/api/health/full`: base de datos legible y escribible y al menos 50 MB libres en el disco de datos.
- **Errores de los visitantes:** los fallos de los scripts de la web en el navegador de un visitante llegan a los registros de Render como líneas `client_error` (sin cookies ni direcciones IP).
- **Publicación tras las pruebas:** Render solo despliega un commit de código cuando pasan las comprobaciones de GitHub. Durante los segundos que dura un despliegue, las peticiones de cuentas y Pick’em se reintentan solas.

Véase [publicación](docs/PUBLICACION.md) para los detalles de fiabilidad.

El resumen aparece en [GitHub Actions](https://github.com/bryancubeles7e9-ai/UFCinfo/actions). La recepción de notificaciones depende de las preferencias de cada usuario en GitHub. Una búsqueda sin rumores nuevos es válida y no genera una alerta por sí sola. El vigilante no consulta APIs deportivas ni corrige datos automáticamente. Véase [Alertas de automatización](docs/DATA_ALERTS.md) para los umbrales y sus límites.

Las pruebas automáticas simulan fallos del proveedor, resultados incompletos y recuperación de perfiles. Se ejecutan sin claves ni consultas de pago; complementan la comprobación con veladas reales.

## Estado de validación

Documentación revisada a **28 de noviembre de 2026**. El estado distingue funciones implementadas de verificaciones reales todavía pendientes:

| Automatización | Estado | Qué falta comprobar |
| --- | --- | --- |
| **Rumores** | Búsqueda y publicación comprobadas en uso; **en pausa** desde el 25 de noviembre de 2026. | Al reanudarla, comprobar la primera búsqueda y el saldo de TwitterAPI.io. |
| **Actualización tras una velada** | Parcialmente validada; parche y reintento de las 10:00 implementados. | Comprobar en la próxima velada que resultados, récords y estadísticas se completan, y que la cartelera sigue visible si la fuente se retrasa. |
| **Incorporación de nuevos eventos** | Validada el 18 de noviembre de 2026: el calendario oficial de UFC incorporó automáticamente tres veladas nuevas (5 de diciembre, 23 de enero y 13 de febrero) y verificó las 8 próximas. | — |
| **Perfiles de luchadores nuevos** | Validada el 25 de noviembre de 2026 con pruebas reales: los participantes de próximas veladas y los clasificados sin ficha se añaden solos desde UFC.com, sin duplicados. | Ver el primer debutante real que llegue sin ficha. |
| **Vídeos de peleas** | Validada el 28 de noviembre de 2026: los cuatro canales oficiales y Eurosport España se leen a diario y se revisaron a mano los emparejados (revanchas, nombres transliterados y duraciones). | Ver cómo se añaden los vídeos de la próxima velada. |
| **Horarios por bloque** | Consulta oficial y cálculo de estimaciones implementados para todas las próximas veladas del calendario de UFC. | Seguir verificando cambios de horario y de orden antes de cada evento. |

Que una tarea termine sin errores no garantiza que el proveedor ya haya publicado toda la información. La fase de automatización se dará por cerrada cuando estos tres procesos estén comprobados con casos reales.

## Cómo se tratan los rumores

> **En pausa desde el 25 de noviembre de 2026.** La búsqueda en TwitterAPI.io está detenida y la web muestra las publicaciones ya recopiladas con el aviso «Búsqueda de rumores en pausa». La comprobación gratuita de confirmaciones en UFC.com sigue activa. Para reanudarla basta con poner `"enabled": true` en `scripts/rumor-sync.config.json` (y la clave de GitHub vigente en la tarea de cron-job.org si se vuelve a activar); la primera búsqueda correcta retira el aviso.

La búsqueda revisa una ventana solapada de las últimas 24 horas para recuperar publicaciones que aparezcan tarde en el buscador. El sistema evita duplicados, agrupa referencias a un mismo posible combate y filtra contenido ajeno a UFC o que no identifica una pelea válida. También contrasta las propuestas con las carteleras oficiales disponibles para evitar presentar peleas ya anunciadas como nuevas especulaciones.

Cuando otra automatización actualiza el repositorio al mismo tiempo, la publicación de rumores reintenta el guardado hasta cinco veces sin repetir la búsqueda de pago. Un conflicto que no se pueda integrar queda marcado como fallo para revisión.

Una búsqueda puede completarse sin añadir nada: puede no haber publicaciones nuevas válidas o pueden descartarse por los filtros. **Un rumor no equivale a un combate confirmado.** Las comprobaciones dependen de la cobertura y actualización de las fuentes.

Más información: [Funcionamiento de rumores](docs/RUMORES.md) y [criterios del filtro](docs/RUMOR_FILTER.md).

## Alcance actual

- Los resultados y las estadísticas son copias actualizadas periódicamente; no hay seguimiento en directo golpe a golpe.
- Las carteleras incluyen **preliminares y preliminares previas disponibles**. Las veladas futuras pueden estar incompletas; un debutante sin ficha oficial en UFC.com se añade cuando UFC la publica.
- Algunos perfiles tienen campos pendientes porque no hay información suficientemente documentada. Los datos ausentes no se inventan.
- Una fuente puede tardar en actualizar un récord, una estadística o una fotografía después del combate.
- Fight Lab compara datos publicados; no calcula probabilidades de victoria ni predicciones.

## Próxima fase

CageInfo empieza como proyecto personal y muestra de desarrollo, aspira a ser una **comunidad internacional de aficionados a las MMA** y, cuando tenga público, a cubrir sus costes. La base técnica (fase 1) quedó completada en noviembre de 2026. Las siguientes fases, con plazos orientativos:

1. **Lanzamiento público internacional** (dic. 2026 – feb. 2027): dominio propio, direcciones indexables por luchador y velada, inglés al mismo nivel que el español, privacidad y copias de seguridad.
2. **Aplicación instalable (PWA) y notificaciones** (mar. – may. 2027): instalación desde el navegador y avisos de combates, cierre de Pick’em y resultados.
3. **Comunidad** (jun. – ago. 2027): ligas privadas de Pick’em, perfiles públicos opcionales y compartir pronósticos.
4. **Otras promotoras de MMA** (sep. – nov. 2027), empezando por una con fuentes oficiales fiables.

A lo largo de todas las fases se busca la sostenibilidad económica (publicidad discreta, patrocinios y, más adelante, funciones opcionales). La publicación en tiendas de aplicaciones queda para cuando la PWA demuestre demanda. Detalles e indicadores de cada fase en la [hoja de ruta](docs/ROADMAP.md).

## Enlaces para compartir

Cada luchador, velada y ranking tiene su propia dirección (por ejemplo, `/luchadores/ilia-topuria`, `/carteleras/ufc-335` o `/rankings/peso-ligero`), con su título y su foto en la vista previa de WhatsApp o de las redes (en el idioma desde el que se comparte: español, inglés o catalán), y aparecen en el mapa del sitio para los buscadores. Las fichas y las carteleras incluyen un botón para compartirlas. Detalles en `docs/PUBLICACION.md`.

## Privacidad

La política de privacidad y el aviso legal están en **/privacidad** (incluye cómo se carga el reproductor de YouTube). Cada usuario puede descargar sus datos o eliminar su cuenta desde «Mi cuenta». El responsable y el contacto se configuran en Render (`PRIVACY_OWNER`, `PRIVACY_CONTACT`). Detalles en `docs/PUBLICACION.md`.

## Ejecutar el proyecto en local

La interfaz utiliza **HTML, CSS y JavaScript**. El código de `assets/js` se agrupa en `assets/js/app.bundle.js` con `node scripts/build-bundle.mjs` (requiere esbuild; ver `docs/PUBLICACION.md`); hay que regenerarlo tras cada cambio en `assets/js` o `assets/css` (el mismo comando genera `assets/css/app.css`). El servidor de cuentas utiliza **Python y SQLite**.

Con Python 3.10 o posterior y soporte para `hashlib.scrypt`, desde la raíz del repositorio:

```bash
python3 server.py
```

Abre **http://127.0.0.1:8780**. No se necesitan paquetes adicionales para el servidor. La base de datos local se crea en `.ufcinfo-data/accounts.sqlite3` y no debe añadirse al repositorio.

Un servidor estático como Live Server permite explorar el modo invitado, pero no ejecuta las cuentas. Abrir `index.html` directamente con doble clic no basta para cargar los módulos JavaScript.

### Velocidad de carga

El servidor envía comprimidos (gzip) el código, los estilos y los datos, y responde «sin cambios» (304) cuando el navegador ya tiene la versión actual. Cada foto tiene una copia WebP mucho más ligera junto al original, que se sirve a los navegadores compatibles; tras añadir fotos a mano, ejecuta `python3 scripts/optimize-images.py` (necesita Pillow). La actualización automática de datos crea esas copias por sí sola. Las tipografías se sirven desde `assets/fonts/` en lugar de Google Fonts, y la portada reserva su espacio para que la página no salte al cargar.

Las claves de los proveedores se configuran en el entorno de las automatizaciones y nunca deben incluirse en el código ni enviarse al navegador. Para usar la copia de datos existente en local no necesitas contratar esas APIs.

## Organización del repositorio

| Ruta | Contenido |
| --- | --- |
| `index.html` | Estructura de la interfaz. |
| `assets/css/` y `assets/js/` | Estilos, navegación, vistas e interacciones. |
| `assets/data/` | Copias publicadas de eventos, rankings, rumores y datos de luchadores; `ufc-events-archive.json` (temporadas 2023–2025), `fight-history.json` (historial de combates) y `fight-videos.json` (vídeos enlazados). |
| `assets/images/` | Recursos gráficos y fotografías. |
| `server.py` | Servidor web y API de cuentas, seguimiento y Pick’em. |
| `pickem.py` | Pronósticos, cierre, cálculo de puntos e historial del ranking. |
| `scripts/` | Importadores y tareas de sincronización; `probe-ufc-profiles.py` consulta fichas oficiales para revisiones manuales. |
| `.github/workflows/` | Ejecución de las automatizaciones y sus comprobaciones. |
| `tests/` | Pruebas de datos, interfaz y servidor. |
| `docs/` | Fuentes, decisiones y guías técnicas. |
| `render.yaml` | Configuración de alojamiento en Render. |

La integración de **Google AdSense** está preparada con dos ubicaciones discretas (Inicio y final de Carteleras), pero permanece **desactivada** hasta configurar la cuenta real, los bloques, una CMP certificada y la información de privacidad. No se conecta con Google ni muestra huecos mientras no esté lista. Véase [configuración y activación de publicidad](docs/ADSENSE.md).

Para profundizar: [datos y procedencia](docs/DATOS.md), [APIs y eventos](docs/API.md), [récords y estadísticas](docs/FIGHTER_RECORDS.md), [cuentas](docs/CUENTAS.md) y [publicación](docs/PUBLICACION.md).

Si detectas un dato incorrecto o un fallo, puedes [abrir una incidencia](https://github.com/bryancubeles7e9-ai/UFCinfo/issues) indicando la sección, el luchador o evento afectado y, si es posible, una fuente o los pasos para reproducirlo.

