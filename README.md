# Extractor ADN · plugin para Claude Code

Plugin para **Claude Code** que analiza un canal de YouTube y genera un informe en PDF con su "ADN": títulos, miniaturas, estructura de los guiones, estilo visual, ritmo de edición y qué tienen en común sus videos más vistos.

Lo armé para estudiar canales antes de crear contenido propio, y como práctica de cómo empaquetar una **skill** con **scripts** en un plugin que se instala con dos comandos.

## Cómo funciona

1. Le pedís a Claude Code: **"extraer ADN de @nombredelcanal"**.
2. Un script en Python lista los videos del canal y propone los 5 más vistos de los últimos 4 meses, más uno de contraste.
3. Otro script baja los datos necesarios (transcripciones, fotogramas, miniaturas) y **mide** la edición: segundos por corte, ritmo de la narración, volumen y silencios.
4. Claude hace el análisis a partir de esos datos, marcando cada afirmación como **[medido]**, **[observado]** o **[deducido]** para no inventar nada.
5. Un último script arma el **PDF** y lo guarda en tu carpeta.

```
plugins/extractor-adn/
├── .claude-plugin/plugin.json      # datos del plugin
└── skills/extractor-adn/
    ├── SKILL.md                    # instrucciones para el agente
    ├── references/plantilla.md     # estructura del informe
    └── scripts/
        ├── collect.py              # lista videos, baja datos y mide la edición
        └── build_pdf.py            # arma el PDF
```

## Instalación

En Claude Code:

```
/plugin marketplace add codeleinermj/extractoradnchannel
/plugin install extractor-adn@extractoradnchannel
```

Después cerrá y volvé a abrir Claude Code.

### Requisitos

| Qué | Windows | Mac |
|---|---|---|
| Python 3.9+ | python.org (marcar "Add Python to PATH") | ya viene, o `brew install python` |
| yt-dlp y markdown | `python -m pip install --user -U yt-dlp markdown` | `python3 -m pip install --user -U yt-dlp markdown` |
| ffmpeg | `winget install Gyan.FFmpeg` | `brew install ffmpeg` |
| Edge o Chrome | Edge ya viene en Windows | instalar Google Chrome |

La primera vez, el plugin revisa que todo esté instalado y avisa qué falta.

## Si algo falla

- **"FALTA …" en el chequeo:** instalá lo que indica y volvé a intentar.
- **Error 403 al bajar un video:** pedile que lo corra de nuevo; solo rehace lo que falló.
- **Dejó de funcionar de un día para otro:** actualizá yt-dlp con el comando de la tabla (YouTube cambia seguido).

## Para actualizar el plugin

1. Editar los archivos en `plugins/extractor-adn/skills/extractor-adn/`.
2. Subir la versión en `plugins/extractor-adn/.claude-plugin/plugin.json` y en `.claude-plugin/marketplace.json`.
3. Validar con `claude plugin validate .`

## Tecnologías

`Python` · `yt-dlp` · `FFmpeg` · `Claude Code (plugins y skills)`
