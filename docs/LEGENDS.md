# Leyendas retiradas

«Leyenda» es una selección editorial de CageInfo, independiente de tener un cinturón actual o anterior. Se exige `legend: true` y `careerStatus: "retired"`; la retirada por sí sola no otorga el distintivo. No equivale a un título oficial de UFC.

Primera selección (14 de octubre de 2026): Georges St-Pierre, Khabib Nurmagomedov, Daniel Cormier, Joanna Jędrzejczyk, Frankie Edgar y Maurício «Shogun» Rua. Sus perfiles y reportajes UFC documentan el retiro y su trayectoria. Cada ficha conserva `retirementSource`, `legendSource` y `legendConsulted` en el directorio y manifiesto.

Las fichas incluyen fotos y estadísticas de los perfiles oficiales UFC. El país representado procede de banderas en carteleras oficiales. Las guardias proceden de la copia fechada de UFC Stats/TidyTuesday del 7 de julio de 2026. Las fuentes de formación se conservan por separado.

La insignia de laureles y el borde violeta aparecen en el catálogo, con filtro «Leyendas retiradas». El perfil explica el reconocimiento y enlaza la fuente. Mi esquina y Fight Lab también muestran la insignia. Se mantienen seguimiento, búsqueda y comparación.

Los cinturones son históricos (`former`). La sincronización de rankings no debe promover a un luchador marcado como retirado. Un regreso requiere revisar manualmente su estado y fuentes; no se infiere del ranking. La sincronización habitual de récords solo consulta participantes de eventos recientes, por lo que estas fichas no añaden consultas periódicas. Una actualización completa explícita puede volver a consultar sus perfiles.

Dustin Poirier añadido el 14 de octubre de 2026. La ficha conserva su título interino de peso ligero de 2019 en la nota de trayectoria; no se registra como título absoluto ni BMF. Su retiro está documentado por UFC tras UFC 318.

## Salón de leyendas (26 de noviembre de 2026)

La colección pasa de 7 a 41 leyendas: todos los luchadores retirados del **Salón de la Fama de UFC** (alas moderna y de pioneros), más la selección propia de CageInfo (Dustin Poirier). Amanda Nunes, también en el Salón de la Fama, queda fuera mientras su perfil de UFC la marque como «Active».

- **Fuente de verdad:** `docs/legends.json`. Cada leyenda tiene su ala, el año de ingreso (solo cuando UFC lo publica de forma explícita), sus cinturones de UFC históricos, una nota en español con su versión en inglés y en catalán, y la página y la foto oficiales del Salón de la Fama.
- **Aplicar cambios:** `python3 scripts/import-legends.py` importa los perfiles que falten desde UFC.com, marca a cada uno como leyenda retirada, guarda la foto del Salón de la Fama en `assets/images/legends/` (se usa también como retrato si UFC no publica uno) y genera las traducciones en `assets/js/i18n/legend-notes.js`. Con `--check` solo comprueba en UFC.com que nadie haya vuelto a competir. Después conviene ejecutar `python3 scripts/optimize-images.py`.
- **Interfaz:** en Luchadores › Leyendas aparece el Salón de leyendas, con cifras, filtros por ala y una galería ordenada por año de ingreso. La ficha muestra la foto, el ala y el año, la nota y el enlace al Salón de la Fama.
- **Nuevos miembros:** cuando UFC anuncie una nueva promoción, se añade su entrada a `docs/legends.json` (con la nota y sus traducciones) y se vuelve a ejecutar el script. `tests/test-legends.mjs` falla si a alguna leyenda le falta la foto, la nota o una traducción.

## Selección CageInfo: retiradas recientes (26 de noviembre de 2026)

Dustin Poirier y Jon Jones forman la selección propia de CageInfo y aparecen primero en el Salón de leyendas, con el año de retiro (2025), una nota y sus momentos clave en tres idiomas. Jones tiene sus cinturones del peso semipesado y del peso pesado; el título de Poirier era interino, así que figura en la nota y no como cinturón absoluto.

UFC.com todavía los lista como «Active», aunque ninguno ha vuelto a pelear: Poirier se despidió en UFC 318 (julio de 2025) y Jones dejó vacante el título del peso pesado en junio de 2025. El campo `retirementReviewed` de `docs/legends.json` deja constancia de esa revisión manual con fecha, y solo con él el script acepta a un luchador que UFC.com marca como activo. Si alguno vuelve a competir, hay que quitarlo de la lista.

## Leyendas en la portada

Inicio muestra el bloque «Del Salón de leyendas» con tres leyendas que cambian cada día (las mismas para todos los visitantes ese día) y un enlace que abre Luchadores con la colección Leyendas seleccionada.

## Ficha propia de las leyendas

Al abrir una leyenda no se muestra la ficha general (guardia, base marcial, estadísticas, historial…), que para los luchadores retirados quedaba casi vacía, sino una ficha propia (`assets/js/legend-profile.js`):

- la foto del Salón de la Fama a gran tamaño, con el nombre, el apodo, el ala y el año encima;
- solo lo esencial: récord, categoría, ala y año del Salón de la Fama (o año de retiro en la selección CageInfo) y sus cinturones de UFC;
- **«Su historia»**: un resumen de tres o cuatro frases de su trayectoria, en español, inglés y catalán (`story`, `storyEn` y `storyCa` en `docs/legends.json`, basados en los textos del Salón de la Fama y los perfiles de UFC.com);
- seguir, compartir y el enlace al Salón de la Fama.

Al añadir una leyenda nueva hay que escribir también su historia y sus traducciones; `tests/test-legends.mjs` falla si falta alguna.

## Más leyendas de la selección CageInfo (26 de noviembre de 2026)

Se suman a la selección propia, con foto de UFC.com, historia y momentos clave en tres idiomas: **Stipe Miocic** (retirado en 2024), **Glover Teixeira** (2023), **Carlos Condit** (2021), **Dan Henderson** (2016) y **Brock Lesnar** (2016). UFC.com marca a los cinco como «Retired». Al no estar en el Salón de la Fama, su foto apaisada procede de reportajes de UFC.com. El récord de Lesnar es el real, 5-3-0, con una nota: su victoria en UFC 200 se anuló tras un positivo, aunque UFC.com muestra 6-3-0 (campos `record` y `recordNote` de `docs/legends.json`). La sincronización de récords no toca a las leyendas retiradas, para que no lo sobrescriba. El Salón de leyendas reúne ahora 47 luchadores.
