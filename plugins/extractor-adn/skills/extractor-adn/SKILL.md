---
name: extractor-adn
description: Extrae el ADN de un canal de YouTube (guion, títulos, miniaturas, estilo visual, edición medida, fórmula viral) y entrega "ADN - [Canal] (@usuario).pdf". Usar cuando el usuario diga "extraer ADN", "analizar canal", "ADN de [canal]" o pegue un canal para analizar.
---

# EXTRACTOR ADN (versión Claude Code)

Hace lo mismo que el PDF "EXTRACTOR ADN", pero lo mecánico lo hacen dos scripts y vos solo hacés el análisis.

## Reglas

- Todo lo que ve el usuario va en **español neutro**. Títulos, transcripciones y tags quedan en su idioma original.
- **Antes de cada comando, una línea** que diga qué hace (ej.: "Corriendo script: listando los videos del canal y proponiendo los 5 top").
- **No leas** transcripciones, data.json ni páginas web enteras: todo lo que necesitás está en `candidatos.md`, `resumen.md` y las imágenes.
- Nunca inventes datos. Marcá cada afirmación: **[medido]**, **[observado]** (fotogramas, miniaturas, datos públicos) o **[deducido]**.
- **Capa de escucha PENDIENTE:** voz, emoción, música y efectos no se escuchan. Se deducen del texto, de los créditos de música y del volumen medido. Género, edad y timbre de la voz: "no disponible". No mandes al usuario a Gemini ni a otra app a "mirar" videos.
- Sin nombres de usuario de los comentaristas.
- Carpeta de trabajo: `<scratchpad>/adn-<handle>` (o una carpeta temporal si no hay scratchpad).
- **Biblioteca de ADN:** la ruta está en `~/.extractor-adn/biblioteca.txt` (en Windows: `C:\Users\<usuario>\.extractor-adn\biblioteca.txt`). Va fuera de la carpeta de la skill para que las actualizaciones no la borren. Si el archivo no existe, preguntá una vez "¿En qué carpeta guardas tu biblioteca de ADN?" y guardá la respuesta ahí.
- **Scripts:** están en la carpeta `scripts/` junto a este SKILL.md. Abajo, `S` = esa carpeta (ruta absoluta).
- **Python:** `python` en Windows, `python3` en Mac/Linux, **sin** `-I` (las librerías suelen estar en el site del usuario).
- **Primera vez en una computadora:** corré `python "$S/collect.py" check`. Si falta algo, mostrale al usuario lo que dice el chequeo (cómo instalar cada pieza) y esperá.

## Paso 1 — Canal

Si el usuario no lo dio, preguntá exactamente:
> ¿Qué canal quieres analizar? Pega el link del canal, el @usuario o el nombre.
> ¿Y qué videos estudio: videos largos, Shorts o ambos? (por defecto: videos largos)

## Paso 2 — Lista y propuesta (≈2 min)

`python "$S/collect.py" list "<canal>" --dir "<DIR>" --type long|shorts|both [--months 4]`

Los 5 top y el contraste salen de los videos de los **últimos 4 meses** (con al menos 14 días), para que el ADN refleje el estilo ACTUAL. Si no hay suficientes, el script amplía a 6 y 12 meses y lo avisa. El top 22 histórico es solo para títulos y temas, no para el estilo.

Leé `candidatos.md` (es corto) y mostrá:

```
Videos que voy a analizar:
TOP 1. [título] — [vistas] — [duración]
…
CONTRASTE. [título] — [vistas] — [duración] (por debajo del promedio)
Escribe "empezar" para extraer el ADN, o cambia algún video (ej.: "reemplazar 3 por [link]", "sin contraste").
```
Esperá la respuesta. El usuario puede dar su propia lista de links: aceptala tal cual.
Preguntá también con qué **nombre conoce el canal** si el nombre de YouTube parece distinto (ej.: "Mr Sticky" vs @TeloPintoFacil → "Te lo Pinto Fácil").

## Paso 3 — Medir todo (en segundo plano, varios minutos)

`python "$S/collect.py" run --dir "<DIR>" --top id1,id2,id3,id4,id5 --contrast idC`

Corrélo con `run_in_background` (≈2 min para 7 videos). Si algún video sale con ERROR o "FALTA MEDICIÓN" (YouTube a veces da 403), volvé a correr el mismo comando: reutiliza lo ya medido y rehace solo lo que falló (`--force` para rehacer todo). Si sigue fallando, ese dato va como "no disponible". Cuando termine:
1. Leé `resumen.md` completo.
2. Mirá `img/miniaturas.jpg`, `img/fotogramas_top_*.jpg` y `img/fotogramas_contraste.jpg`. Si hace falta ver cómo se arma un plano, mirá un solo `img/<id>_hook.jpg`.
3. Si querés datos del canal que el script no trae (fecha de creación, vistas totales, país): una sola consulta a la página "Acerca de" en el navegador; si no, "no disponible".

## Paso 4 — Escribir el análisis

Copiá `references/plantilla.md` a `<DIR>/analisis.md` y completalo. Las tablas, imágenes y anexos los pone el script con los marcadores `{{...}}`: no los escribas a mano.
Clasificación de patrones: con N videos top, CORE = presente en ≥ N−1, FRECUENTE = en ≥ N/2, ÚNICO = el resto. Compará siempre con el contraste para ver qué marca la diferencia.

## Paso 5 — PDF

`python "$S/build_pdf.py" --dir "<DIR>" --analysis "<DIR>/analisis.md" --out "<BIBLIOTECA>/ADN - <Nombre del canal> (@usuario).pdf"`

Si avisa de marcadores sin reemplazar, corregí `analisis.md` y volvé a correrlo.

## Paso 6 — Cierre

Resumen en 6–10 líneas: mecanismo, 3 patrones CORE, lo que más marca la diferencia, wps del ADN, la voz en una línea (deducida), el estilo de edición en una línea. Terminá exactamente con:
> ADN listo. Guárdalo en tu biblioteca de ADN: puedes reutilizarlo para cada video en este estilo.
