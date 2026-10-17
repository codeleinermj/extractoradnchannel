"""EXTRACTOR ADN - armador del PDF.

  build_pdf.py --dir DIR --analysis DIR/analisis.md --out "C:/.../ADN - Canal (@usuario).pdf"

Convierte analisis.md (escrito por el modelo) a HTML, reemplaza los marcadores {{...}} con tablas e
imágenes generadas desde DIR/data.json y DIR/channel.json, agrega los anexos y lo imprime a PDF con
Edge o Chrome. Si no hay navegador, deja el HTML junto al PDF pedido.
"""
import argparse, base64, html, json, os, re, shutil, subprocess, sys

import markdown

e = html.escape

def n(x):
    return f"{x:,}".replace(",", ".") if isinstance(x, int) else "n/d"

def mmss(s):
    s = int(s or 0)
    return f"{s // 60}:{s % 60:02d}"

def date(d):
    return f"{d[6:8]}/{d[4:6]}/{d[:4]}" if d else "n/d"

def img(path):
    if not os.path.exists(path):
        return "<p><i>imagen no disponible</i></p>"
    return f'<img src="data:image/jpeg;base64,{base64.b64encode(open(path, "rb").read()).decode()}">'

def table(head, rows):
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{h}</tr>{b}</table>"

def browser():
    for p in [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]:
        if os.path.exists(p):
            return p
    return shutil.which("msedge") or shutil.which("google-chrome") or shutil.which("chromium")

CSS = """
@page { size: A4; margin: 16mm 15mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; color: #1d1d1f; line-height: 1.45; }
h1 { font-size: 22pt; margin: 0 0 4px; } h2 { font-size: 14pt; border-bottom: 2px solid #c0392b; padding-bottom: 3px; margin-top: 22px; page-break-after: avoid; }
h3 { font-size: 11.5pt; margin: 14px 0 4px; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 9pt; }
th, td { border: 1px solid #ccc; padding: 4px 6px; vertical-align: top; text-align: left; } th { background: #f2f2f2; } tr { page-break-inside: avoid; }
blockquote { background: #f7f4ee; border-left: 4px solid #c0392b; margin: 8px 0; padding: 6px 10px; }
code { font-family: Consolas, monospace; font-size: 9pt; } .meta { color: #555; font-size: 9pt; } .tr { font-size: 9pt; text-align: justify; }
img { width: 100%; border: 1px solid #ddd; margin: 4px 0; } .pb { page-break-before: always; }
"""

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True); p.add_argument("--analysis", required=True); p.add_argument("--out", required=True)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    D = a.dir
    data = json.load(open(os.path.join(D, "data.json"), encoding="utf-8"))
    ch, V = data.get("channel") or {}, [v for v in data["videos"] if "error" not in v]
    tops = [v for v in V if v["label"] != "CONTRASTE"]

    R = {}
    R["TABLA_VIDEOS"] = table(["Etiqueta", "Título original", "Vistas", "Likes (ratio)", "Publicado", "Duración", "Pistas de audio"],
        [[v["label"], e(v["title"]), n(v["views"]), f"{n(v['likes'])} ({v['likes'] / v['views'] * 100:.1f}%)" if v.get("likes") and v.get("views") else "n/d",
          date(v["date"]), mmss(v["dur"]), v["audio_tracks"]] for v in V])
    R["TABLA_WPS"] = table(["Video", "Palabras", "Narración", "wps", "wps gancho", "wps resto", "Palabras por frase", "2.ª persona /1000"],
        [[v["label"], n(v["words"]), mmss(v["narr_s"]), f"<b>{v['wps']}</b>", v["hook_wps"], v["rest_wps"], v["words_per_sentence"],
          v["second_person_per_1000"] if v["second_person_per_1000"] is not None else "n/d"] for v in V])
    R["TABLA_CORTES"] = table(["Video", "Promedio por corte", "Primer minuto", "Medio", "Últimos 2 min", "LUFS", "Rango (LU)", "Silencios ≥0,4 s"],
        [[v["label"], f"{v['s_per_cut']} s", f"{v['s_per_cut_min1']} s", f"{v['s_per_cut_middle']} s", f"{v['s_per_cut_last2']} s",
          v["lufs"], v["lra"], v["silences"]] for v in V])
    R["TABLA_TOP20"] = table(["#", "Título original", "Vistas", "Fecha", "Duración"],
        [[i, e(r["title"] or ""), n(r["views"]), date(r["date"]), mmss(r["dur"])] for i, r in enumerate(ch.get("top22", []), 1)])
    R["TABLA_TAGS"] = table(["Video", "Tags"], [[v["label"], e(", ".join(v["tags"]) or "no disponible")] for v in V])
    R["WPS_ADN"] = f"{sum(v['wps'] for v in tops) / max(len(tops), 1):.1f}".replace(".", ",")
    R["IMG_MINIATURAS"] = img(os.path.join(D, "img", "miniaturas.jpg"))
    R["IMG_FOTOGRAMAS"] = "".join(img(os.path.join(D, "img", f"{v['id']}_grid.jpg")) + f"<p class='meta'>{v['label']}</p>" for v in tops)
    R["IMG_CONTRASTE"] = "".join(img(os.path.join(D, "img", f"{v['id']}_grid.jpg")) for v in V if v["label"] == "CONTRASTE")
    R["ANEXO_A"] = "".join(
        f"<h3>{v['label']} — {e(v['title'])}</h3><p class='meta'>https://www.youtube.com/watch?v={v['id']} · {mmss(v['dur'])} · "
        f"{n(v['words'])} palabras · {v['wps']} wps · subtítulos {v['caption_track'] or 'no disponibles'}</p>"
        f"<p class='tr'>{e(open(os.path.join(D, 'tx', v['id'] + '.txt'), encoding='utf-8').read())}</p>" for v in tops)
    R["ANEXO_B_MEDIDO"] = "".join(
        f"<p><b>{v['label']} — medido:</b> {v['cuts']} cortes ({v['s_per_cut']} s) · LUFS {v['lufs']} · silencios {v['silences']} · "
        f"2.ª persona {v['second_person_per_1000']}/1000 · cifras {v['numbers']} · niveles: {e(' | '.join(x[:40] for x in v['levels'])) or 'ninguno'}</p>"
        for v in V)

    md = open(a.analysis, encoding="utf-8").read()
    if "{{ANEXO_A}}" not in md:
        md += "\n\n<div class='pb'></div>\n\n## ANEXO A — TRANSCRIPCIONES COMPLETAS\n\n{{ANEXO_A}}\n"
    if "{{ANEXO_B_MEDIDO}}" not in md and "ANEXO B" not in md:
        md += "\n\n<div class='pb'></div>\n\n## ANEXO B — NOTAS DE OBSERVACIÓN\n\n{{ANEXO_B_MEDIDO}}\n"
    body = markdown.markdown(md, extensions=["tables"])
    for k, val in R.items():
        body = body.replace(f"<p>{{{{{k}}}}}</p>", val).replace(f"{{{{{k}}}}}", val)
    left = sorted(set(re.findall(r"\{\{[A-Z_0-9]+\}\}", body)))
    title = os.path.splitext(os.path.basename(a.out))[0]
    page = f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>{e(title)}</title><style>{CSS}</style></head><body>{body}</body></html>"
    hpath = os.path.join(D, "adn.html")
    open(hpath, "w", encoding="utf-8").write(page)
    b = browser()
    if not b:
        alt = os.path.splitext(a.out)[0] + ".html"
        shutil.copy(hpath, alt)
        print(f"Sin navegador para imprimir: dejé el HTML en {alt}. Abrilo y guardalo como PDF.")
        return
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    url = "file:///" + os.path.abspath(hpath).replace("\\", "/")
    subprocess.run([b, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={os.path.abspath(a.out)}", url],
                   capture_output=True)
    print(f"PDF: {a.out} ({os.path.getsize(a.out) // 1024} KB)" if os.path.exists(a.out) else "ERROR: no se generó el PDF")
    if left:
        print("Aviso: marcadores sin reemplazar:", left)

if __name__ == "__main__":
    main()
