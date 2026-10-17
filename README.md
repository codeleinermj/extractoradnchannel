# extractoradnchannel — EXTRACTOR ADN para Claude Code

Herramientas para crear videos de YouTube con **Claude Code** (app de escritorio, pestaña Code, o terminal).

| Plugin | Qué hace |
|---|---|
| **extractor-adn** | Analiza un canal de YouTube y entrega **"ADN - [Canal] (@usuario).pdf"**: títulos, miniaturas, estilo visual, guion, edición medida y fórmula viral. |

## Instalar (una sola vez)

### 0. Acceso (el repo es privado)

1. Pásale tu **usuario de GitHub** a Leiner para que te invite, y **acepta la invitación** (llega por mail o en github.com/notifications).
2. Conecta GitHub en tu PC: instala **GitHub CLI** (`winget install GitHub.cli` en Windows, `brew install gh` en Mac) y corre `gh auth login` → GitHub.com → HTTPS → "Login with a web browser".

### 1. Agregar el marketplace e instalar el plugin

En Claude Code, escribe estos dos comandos:

```
/plugin marketplace add codeleinermj/extractoradnchannel
/plugin install extractor-adn@extractoradnchannel
```

Después **cierra y vuelve a abrir Claude Code**.

### 2. Activar la actualización automática

Escribe `/plugin`, entra en **Marketplaces**, elige **extractoradnchannel** y activa **auto-update**. Así, cada vez que abras Claude Code, se baja la última versión sola.

Para actualizar a mano en cualquier momento:

```
/plugin marketplace update extractoradnchannel
```

### 3. Instalar lo que usa el extractor

| Qué | Windows | Mac |
|---|---|---|
| Python 3.9+ | python.org (marca "Add Python to PATH") | ya viene, o `brew install python` |
| yt-dlp y markdown | `python -m pip install --user -U yt-dlp markdown` | `python3 -m pip install --user -U yt-dlp markdown` |
| ffmpeg | `winget install Gyan.FFmpeg` | `brew install ffmpeg` |
| Edge o Chrome | Edge ya viene en Windows | instala Google Chrome |

La primera vez que lo uses, el extractor revisa que todo esté instalado y te dice qué falta.

## Usar

En Claude Code escribe, por ejemplo: **"extraer ADN de @nombredelcanal"**.

1. Te propone los 5 videos con más vistas de los **últimos 4 meses** + 1 de contraste. Escribe **"empezar"** o cambia los que quieras.
2. La primera vez te pregunta **en qué carpeta guardas tu biblioteca de ADN**. Se guarda en `~/.extractor-adn/biblioteca.txt`; las actualizaciones no la borran.
3. Mide todo (unos 3–4 minutos), escribe el análisis y guarda el PDF en tu biblioteca.

## Si algo falla

- **"FALTA …" en el chequeo:** instala lo que indica y vuelve a intentar.
- **Error 403 al bajar un video:** pide que lo corra de nuevo; solo rehace lo que falló.
- **Dejó de funcionar de un día para otro:** actualiza yt-dlp con el comando de la tabla (YouTube cambia seguido).
- **"Repository not found" al agregar el marketplace:** todavía no aceptaste la invitación o no corriste `gh auth login`.
- **La actualización automática no baja versiones nuevas:** como el repo es privado, la actualización al abrir Claude Code puede necesitar un token. Corre `gh auth token`, copia el resultado y guárdalo como variable de entorno `GITHUB_TOKEN` (Windows: `setx GITHUB_TOKEN "el_token"`). O actualiza a mano con `/plugin marketplace update extractoradnchannel`.

---

## Para quien mantiene el repo

1. Edita los archivos en `plugins/extractor-adn/skills/extractor-adn/`.
2. **Sube el número de versión** en `plugins/extractor-adn/.claude-plugin/plugin.json` **y** en `.claude-plugin/marketplace.json` (ej.: 1.0.0 → 1.0.1). Sin cambio de versión, el equipo no recibe la actualización.
3. Revisa: `claude plugin validate .`
4. `git commit` y `git push`.

**Creado por: Leiner**
