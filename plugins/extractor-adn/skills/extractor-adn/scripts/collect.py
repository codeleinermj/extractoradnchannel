"""EXTRACTOR ADN - recolector y medidor.

Dos comandos:
  list  <canal>  --dir DIR [--type long|shorts|both]
        Lista los videos del canal, trae títulos originales del top y propone 5 top + contraste.
        Escribe DIR/channel.json y DIR/candidatos.md (corto, para leer).
  run   --dir DIR --top id1,id2,... [--contrast id]
        Baja subtítulos, datos, comentarios, miniatura, video 360p y audio de cada video (en paralelo),
        mide todo y escribe DIR/data.json, DIR/resumen.md (corto, para leer) e imágenes en DIR/img/.

Requiere: yt-dlp (pip) y ffmpeg en el PATH.
"""
import argparse, json, os, re, statistics, subprocess, sys, time, datetime
from concurrent.futures import ThreadPoolExecutor

try:
    import yt_dlp
except ImportError:  # el chequeo igual tiene que poder correr
    yt_dlp = None

WORKERS = 4


def cmd_check(_a):
    import platform, shutil, importlib.util
    win, mac = platform.system() == "Windows", platform.system() == "Darwin"
    py = "python" if win else "python3"
    items = [
        ("Python 3.9 o más nuevo", sys.version_info >= (3, 9), "Instalá Python desde python.org (en Windows, marcá 'Add Python to PATH')."),
        ("yt-dlp", yt_dlp is not None, f"{py} -m pip install --user -U yt-dlp"),
        ("markdown", importlib.util.find_spec("markdown") is not None, f"{py} -m pip install --user -U markdown"),
        ("ffmpeg", shutil.which("ffmpeg") is not None,
         "winget install Gyan.FFmpeg  (después cerrá y abrí Claude Code)" if win else "brew install ffmpeg" if mac else "sudo apt install ffmpeg"),
        ("Edge o Chrome (para imprimir el PDF)", any(os.path.exists(p) for p in [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]) or bool(shutil.which("google-chrome") or shutil.which("chromium")),
         "Instalá Google Chrome o Microsoft Edge."),
    ]
    ok = True
    for name, good, fix in items:
        print(f"{'OK   ' if good else 'FALTA'} {name}" + ("" if good else f"  →  {fix}"))
        ok &= good
    print("Todo listo." if ok else "Instalá lo que falta y volvé a correr el chequeo.")
    sys.exit(0 if ok else 1)

# ---------- utilidades ----------

def log(msg):
    print(msg, flush=True)

def ydl(extra=None):
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noprogress": True}
    if extra:
        opts.update(extra)
    return yt_dlp.YoutubeDL(opts)

def info(vid, comments=False):
    extra = {}
    if comments:
        extra = {"getcomments": True,
                 "extractor_args": {"youtube": {"max_comments": ["60", "all", "0", "0"], "comment_sort": ["top"]}}}
    with ydl(extra) as y:
        return y.extract_info(f"https://www.youtube.com/watch?v={vid}", download=False)

def fetch(url):
    with ydl() as y:
        return y.urlopen(url).read()

def ff(args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y"] + args,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stderr

def fmt_n(n):
    return f"{n:,}".replace(",", ".") if isinstance(n, int) else "n/d"

def mmss(s):
    s = int(s or 0)
    return f"{s // 60}:{s % 60:02d}"

# ---------- list ----------

def channel_url(arg):
    if arg.startswith("http"):
        return arg.split("?")[0].rstrip("/").removesuffix("/videos").removesuffix("/shorts").removesuffix("/featured")
    if arg.startswith("@"):
        return f"https://www.youtube.com/{arg}"
    return f"https://www.youtube.com/@{arg}"

def flat(url):
    with ydl({"extract_flat": "in_playlist"}) as y:
        try:
            return y.extract_info(url, download=False)
        except Exception:
            return None

def cmd_list(a):
    os.makedirs(a.dir, exist_ok=True)
    base = channel_url(a.channel)
    log(f"Listando videos de {base} …")
    long_ = flat(base + "/videos") if a.type in ("long", "both") else None
    shorts = flat(base + "/shorts")
    meta = long_ or shorts
    if not meta:
        sys.exit("No pude leer el canal. Revisá el link o el @usuario.")
    pool = []
    if a.type in ("long", "both") and long_:
        pool += [dict(e, kind="largo") for e in long_.get("entries") or []]
    if a.type in ("shorts", "both") and shorts:
        pool += [dict(e, kind="short") for e in shorts.get("entries") or []]
    pool = [e for e in pool if e.get("id")]
    views = [e.get("view_count") or 0 for e in pool]
    avg = int(sum(views) / max(len(views), 1))
    med = int(statistics.median(views)) if views else 0
    durs = [e.get("duration") or 0 for e in pool if e.get("duration")]

    # Fechas de los videos recientes (la lista viene de más nuevo a más viejo). El estilo se toma de la
    # ventana reciente (por defecto 4 meses); si no alcanza, se amplía a 6 y 12 meses.
    today = datetime.date.today()
    cut = lambda months: (today - datetime.timedelta(days=int(months * 30.4))).strftime("%Y%m%d")
    two_weeks = (today - datetime.timedelta(days=14)).strftime("%Y%m%d")
    windows = [m for m in (a.months, 6, 12) if m >= a.months]
    det, recent = {}, []

    def row(e):
        d = det.get(e["id"]) or {}
        return {"id": e["id"], "title": d.get("title") or e.get("title"), "views": d.get("view_count") or e.get("view_count"),
                "date": d.get("upload_date"), "dur": d.get("duration") or e.get("duration"), "kind": e["kind"],
                "lang": d.get("language")}

    def eligible(months):
        return [r for r in (row(e) for e in recent) if r["date"] and cut(months) <= r["date"] <= two_weeks]

    lists = []
    if a.type in ("long", "both") and long_:
        lists.append([dict(e, kind="largo") for e in long_.get("entries") or [] if e.get("id")])
    if a.type in ("shorts", "both") and shorts:
        lists.append([dict(e, kind="short") for e in shorts.get("entries") or [] if e.get("id")])
    log(f"Trayendo fechas de los videos recientes (ventana de {a.months} meses) …")
    with ThreadPoolExecutor(WORKERS) as ex:
        for lst in lists:
            wi = 0
            for i in range(0, min(len(lst), 200), 8):
                batch = lst[i:i + 8]
                ids = [e["id"] for e in batch if e["id"] not in det]
                det.update(dict(zip(ids, ex.map(_safe_info, ids))))
                recent += batch
                last = (det.get(batch[-1]["id"]) or {}).get("upload_date") or "99999999"
                while wi < len(windows) and last < cut(windows[wi]):
                    if len(eligible(windows[wi])) >= 6:
                        break
                    wi += 1
                if wi >= len(windows) or (last < cut(windows[wi]) and len(eligible(windows[wi])) >= 6):
                    break
        window = next((m for m in windows if len(eligible(m)) >= 6), windows[-1])
        el = eligible(window)
        by_views = sorted(pool, key=lambda e: -(e.get("view_count") or 0))[:22]
        need = [e["id"] for e in by_views if e["id"] not in det]
        log(f"Trayendo títulos originales del top histórico ({len(need)} videos) …")
        det.update(dict(zip(need, ex.map(_safe_info, need))))

    top22 = [row(e) for e in by_views]
    tops = sorted(el, key=lambda r: -(r["views"] or 0))[:5]
    rest = [r for r in el if r not in tops]
    wmed = int(statistics.median([r["views"] or 0 for r in el])) if el else med
    lows = sorted(rest, key=lambda r: r["views"] or 0)
    lows = [r for r in lows if (r["views"] or 0) < wmed][:4] or lows[:4]
    contrast = lows[0] if lows else None

    ch = {"channel": meta.get("channel") or meta.get("uploader"), "handle": meta.get("uploader_id"),
          "url": base, "followers": meta.get("channel_follower_count"), "description": meta.get("description"),
          "n_long": len(long_.get("entries") or []) if long_ else 0,
          "n_shorts": len(shorts.get("entries") or []) if shorts else 0,
          "avg_views": avg, "median_views": med, "avg_dur_min": round(sum(durs) / max(len(durs), 1) / 60, 1),
          "type": a.type, "top22": top22, "proposal_top": [r["id"] for r in tops],
          "proposal_contrast": contrast["id"] if contrast else None, "contrast_candidates": lows,
          "window_months": window, "window_videos": len(el), "window_median_views": wmed,
          "listed_at": datetime.date.today().isoformat()}
    json.dump(ch, open(os.path.join(a.dir, "channel.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = [f"# {ch['channel']} · {ch['handle']} · {base}",
         f"Suscriptores: {fmt_n(ch['followers'])} · largos: {ch['n_long']} · Shorts: {ch['n_shorts']} · "
         f"vistas promedio: {fmt_n(avg)} · mediana: {fmt_n(med)} · duración promedio: {ch['avg_dur_min']} min",
         "", f"## Propuesta: TOP 5 por vistas de los últimos {window} meses ({len(el)} videos de entre 14 días y {window} meses; mediana de la ventana {fmt_n(wmed)})"]
    if window != a.months:
        L.append(f"AVISO: en {a.months} meses no había suficientes videos; amplié la ventana a {window} meses.")
    for i, r in enumerate(tops, 1):
        L.append(f"TOP {i}. {r['title']} — {fmt_n(r['views'])} — {mmss(r['dur'])} — {r['date']} — {r['id']}")
    if contrast:
        L.append(f"CONTRASTE. {contrast['title']} — {fmt_n(contrast['views'])} — {mmss(contrast['dur'])} — {contrast['date']} — {contrast['id']}")
    L += ["", "## Otros candidatos a contraste (de la misma ventana, por debajo de su mediana)"]
    L += [f"- {r['title']} — {fmt_n(r['views'])} — {r['date']} — {r['id']}" for r in lows]
    L += ["", "## Top 22 histórico por vistas (solo para títulos y temas, no para el estilo)"]
    L += [f"{i}. {r['title']} — {fmt_n(r['views'])} — {r['date']} — {mmss(r['dur'])} — {r['id']}" for i, r in enumerate(top22, 1)]
    open(os.path.join(a.dir, "candidatos.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    log("Listo: candidatos.md")

def _safe_info(v):
    try:
        return info(v)
    except Exception:
        return None

# ---------- run ----------

SECOND = {"es": {"tú", "tu", "tus", "te", "ti", "contigo", "eres", "estás", "estas", "tienes"},
          "en": {"you", "your", "yours", "you're", "you've", "you'll", "yourself"},
          "pt": {"você", "voce", "seu", "sua", "te", "tu", "teu", "tua"}}
REHOOK = {"es": [r"\bpero\b", r"\by entonces\b", r"lo que (todavía )?no sabes", r"aquí (aparece|empieza)", r"\bel problema\b",
                 r"\bsin embargo\b", r"\blo peor\b", r"\bde (repente|pronto)\b", r"\bnadie\b"],
          "en": [r"\bbut\b", r"\band then\b", r"what you don't know", r"\bthe problem\b", r"\bhowever\b", r"\bthe worst\b",
                 r"\bsuddenly\b", r"\bnobody\b"]}
LEVEL = {"es": r"\b(nivel|rango)\s+(\d+|cero|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\b",
         "en": r"\b(level|rank|tier)\s+(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b"}
CTA = r"suscr|subscri|comenta|comment below|dale like|hit like|campan|the bell|miembro|patreon|próximo v[ií]deo|next video"
SPONSOR = r"patrocin|sponsor|brought to you by|código de descuento|discount code"


def pick_caption(inf):
    lang = (inf.get("language") or "").split("-")[0] or "es"
    auto, subs = inf.get("automatic_captions") or {}, inf.get("subtitles") or {}
    for src, key in ((subs, lang), (auto, f"{lang}-orig"), (auto, lang), (subs, f"{lang}-orig")):
        for f in src.get(key) or []:
            if f.get("ext") == "json3":
                return lang, key, f["url"]
    for src in (subs, auto):  # último recurso: cualquier pista original
        for key, fs in src.items():
            if key.endswith("-orig"):
                for f in fs:
                    if f.get("ext") == "json3":
                        return key.split("-")[0], key, f["url"]
    return lang, None, None


def parse_json3(raw):
    segs = []
    for e in json.loads(raw).get("events", []):
        if "segs" not in e:
            continue
        t = re.sub(r"\s+", " ", "".join(s.get("utf8", "") for s in e["segs"])).strip()
        if t:
            segs.append((e["tStartMs"] / 1000, e.get("dDurationMs", 0) / 1000, t))
    return segs


def text_metrics(segs, lang):
    text = re.sub(r"\s+", " ", " ".join(s[2] for s in segs)).strip()
    words = text.split()
    if not segs:
        return {"text": "", "words": 0}
    first, last = segs[0][0], segs[-1][0] + segs[-1][1]
    narr = max(last - first, 1)
    hook = " ".join(s[2] for s in segs if s[0] < first + 30)
    hw = len(hook.split())
    low = " " + text.lower() + " "
    toks = re.findall(r"[\wáéíóúñü']+", low)
    sec = SECOND.get(lang)
    sents = [x for x in re.split(r"[.!?]+", text) if x.strip()]
    ts_lines = [f"{mmss(s[0])} {s[2]}" for s in segs]
    lvl = LEVEL.get(lang)
    return {
        "text": text, "words": len(words), "narr_s": round(narr), "wps": round(len(words) / narr, 2),
        "hook_wps": round(hw / 30, 2), "rest_wps": round((len(words) - hw) / max(narr - 30, 1), 2),
        "words_per_sentence": round(sum(len(x.split()) for x in sents) / max(len(sents), 1), 1),
        "second_person_per_1000": round(sum(1 for w in toks if w in sec) / max(len(toks), 1) * 1000) if sec else None,
        "questions": text.count("?"), "numbers": len(re.findall(r"\b\d[\d.,]*\b", text)),
        "rehooks": {p: n for p in REHOOK.get(lang, []) if (n := len(re.findall(p, low)))},
        "levels": [l for l in ts_lines if lvl and re.search(lvl, l.lower())][:14],
        "cta": [l for l in ts_lines if re.search(CTA, l.lower())][:5],
        "sponsor": [l for l in ts_lines if re.search(SPONSOR, l.lower())][:5],
        "hook": hook, "ending": " ".join(words[-90:]), "ts_lines": ts_lines,
    }


def measure_video(path, dur, img_base):
    out = ff(["-i", path, "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"])
    cuts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", out)]
    def avg(a, b):
        n = len([c for c in cuts if a <= c < b])
        return round((b - a) / n, 1) if n else None
    res = {"cuts": len(cuts), "s_per_cut": round(dur / max(len(cuts), 1), 1), "s_per_cut_min1": avg(0, 60),
           "s_per_cut_middle": avg(dur * 0.4, dur * 0.6), "s_per_cut_last2": avg(max(dur - 120, 0), dur)}
    rate = 16 / max(dur, 16)
    ff(["-i", path, "-vf", f"fps={rate:.5f},scale=320:-1,tile=4x4", "-frames:v", "1", img_base + "_grid.jpg"])
    ff(["-i", path, "-vf", f"fps={8 / max(dur, 8):.5f},scale=320:-1,tile=4x2", "-frames:v", "1", img_base + "_mini.jpg"])
    ff(["-ss", "15", "-t", "6", "-i", path, "-vf", "fps=2,scale=320:-1,tile=4x3", "-frames:v", "1", img_base + "_hook.jpg"])
    return res


def measure_audio(path):
    out = ff(["-i", path, "-af", "ebur128", "-f", "null", "-"])
    i = re.findall(r"I:\s+(-?[0-9.]+) LUFS", out)
    lra = re.findall(r"LRA:\s+([0-9.]+) LU", out)
    sil = ff(["-i", path, "-af", "silencedetect=n=-45dB:d=0.4", "-f", "null", "-"])
    return {"lufs": float(i[-1]) if i else None, "lra": float(lra[-1]) if lra else None,
            "silences": len(re.findall(r"silence_end", sil))}


def download(vid, fmt, outbase):
    opts = {"quiet": True, "no_warnings": True, "noprogress": True, "format": fmt, "outtmpl": outbase + ".%(ext)s",
            "retries": 5, "fragment_retries": 5}
    for attempt in range(3):  # YouTube a veces devuelve 403 pasajeros
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                y.download([f"https://www.youtube.com/watch?v={vid}"])
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    d = os.path.dirname(outbase)
    for f in os.listdir(d):
        if f.startswith(os.path.basename(outbase) + "."):
            return os.path.join(d, f)


def process(vid, label, D):
    t0 = time.time()
    log(f"[{label}] datos, subtítulos y comentarios …")
    inf = info(vid, comments=True)
    lang, track, cap_url = pick_caption(inf)
    segs = parse_json3(fetch(cap_url)) if cap_url else []
    tm = text_metrics(segs, lang)
    open(os.path.join(D, "tx", f"{vid}.txt"), "w", encoding="utf-8").write(tm.pop("text"))
    open(os.path.join(D, "tx", f"{vid}.ts.txt"), "w", encoding="utf-8").write("\n".join(tm.pop("ts_lines")))
    for q in ("maxresdefault", "hqdefault"):
        try:
            open(os.path.join(D, "img", f"thumb_{vid}.jpg"), "wb").write(fetch(f"https://i.ytimg.com/vi/{vid}/{q}.jpg"))
            break
        except Exception:
            pass
    coms = sorted([c for c in (inf.get("comments") or []) if c.get("parent", "root") == "root"],
                  key=lambda c: -(c.get("like_count") or 0))
    desc = inf.get("description") or ""
    m = re.search(r"(m[uú]sica|music)[^\n]*\n(.{0,400})", desc, re.I | re.S)
    rec = {"id": vid, "label": label, "title": inf.get("title"), "views": inf.get("view_count"),
           "likes": inf.get("like_count"), "date": inf.get("upload_date"), "dur": inf.get("duration"),
           "lang": lang, "caption_track": track, "audio_tracks": len({f.get("language") for f in inf.get("formats", []) if f.get("language")}),
           "chapters": [c["title"] for c in inf.get("chapters") or []], "tags": inf.get("tags") or [],
           "music_credits": (m.group(0).strip()[:300] if m else None), "description_head": desc[:400],
           "comments": [{"likes": c.get("like_count"), "text": re.sub(r"\s+", " ", c.get("text", ""))[:220]} for c in coms[:15]],
           **tm}
    rec.update({"cuts": None, "s_per_cut": None, "s_per_cut_min1": None, "s_per_cut_middle": None, "s_per_cut_last2": None,
                "lufs": None, "lra": None, "silences": None})
    try:
        log(f"[{label}] bajando video 360p y midiendo cortes y fotogramas …")
        vpath = download(vid, "bv*[height<=360][ext=mp4]/bv*[height<=360]/worst", os.path.join(D, "media", vid + "_v"))
        rec.update(measure_video(vpath, rec["dur"] or 1, os.path.join(D, "img", vid)))
    except Exception as ex:
        rec["media_error"] = f"video: {ex}"[:200]
        log(f"[{label}] AVISO: no pude bajar el video ({ex}); sigo con el resto")
    try:
        log(f"[{label}] bajando audio original y midiendo volumen …")
        apath = download(vid, f"ba[language^={lang}]/ba", os.path.join(D, "media", vid + "_a"))
        rec.update(measure_audio(apath))
    except Exception as ex:
        rec["media_error"] = (rec.get("media_error", "") + f" audio: {ex}")[:300]
        log(f"[{label}] AVISO: no pude bajar el audio ({ex}); sigo con el resto")
    log(f"[{label}] listo en {int(time.time() - t0)} s")
    return rec


def stack(paths, out):
    paths = [p for p in paths if os.path.exists(p)]
    if not paths:
        return
    ins = sum([["-i", p] for p in paths], [])
    if len(paths) == 1:
        ff(ins + ["-frames:v", "1", out])
    else:
        ff(ins + ["-filter_complex", f"vstack=inputs={len(paths)}", "-frames:v", "1", out])


def cmd_run(a):
    D = a.dir
    for sub in ("tx", "img", "media"):
        os.makedirs(os.path.join(D, sub), exist_ok=True)
    ch = json.load(open(os.path.join(D, "channel.json"), encoding="utf-8")) if os.path.exists(os.path.join(D, "channel.json")) else {}
    tops = [v.strip() for v in a.top.split(",") if v.strip()]
    jobs = [(v, f"TOP {i}") for i, v in enumerate(tops, 1)] + ([(a.contrast, "CONTRASTE")] if a.contrast else [])
    prev = {}
    pj = os.path.join(D, "data.json")
    if os.path.exists(pj) and not a.force:  # reanudar: reusar los videos que ya salieron completos
        prev = {r["id"]: r for r in json.load(open(pj, encoding="utf-8"))["videos"]
                if "error" not in r and "media_error" not in r}
    todo = [(v, l) for v, l in jobs if v not in prev]
    if prev:
        log(f"Reutilizo {len(jobs) - len(todo)} videos ya medidos; proceso {len(todo)}.")
    log(f"Procesando {len(todo)} videos en paralelo ({WORKERS} a la vez) …")
    done = {}
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {v: ex.submit(process, v, l, D) for v, l in todo}
        for v, l in todo:
            try:
                done[v] = futs[v].result()
            except Exception as e:
                log(f"[{l}] ERROR: {e}")
                done[v] = {"id": v, "label": l, "error": str(e)}
    recs = []
    for v, l in jobs:
        r = done.get(v) or prev[v]
        r["label"] = l
        recs.append(r)
    ok = [r for r in recs if "error" not in r]
    # imágenes para mirar: miniaturas en una hoja, fotogramas de a 3 videos
    th = [os.path.join(D, "img", f"thumb_{r['id']}.jpg") for r in ok]
    tdir = os.path.join(D, "img", "_t"); os.makedirs(tdir, exist_ok=True)
    for i, p in enumerate(th):
        ff(["-i", p, "-vf", "scale=640:360", os.path.join(tdir, f"{i:02d}.jpg")])
    ff(["-i", os.path.join(tdir, "%02d.jpg"), "-vf", f"tile=2x{(len(th) + 1) // 2}", "-frames:v", "1", os.path.join(D, "img", "miniaturas.jpg")])
    minis = [os.path.join(D, "img", f"{r['id']}_mini.jpg") for r in ok if r["label"] != "CONTRASTE"]
    for k in range(0, len(minis), 3):
        stack(minis[k:k + 3], os.path.join(D, "img", f"fotogramas_top_{k // 3 + 1}.jpg"))
    for r in ok:
        if r["label"] == "CONTRASTE":
            stack([os.path.join(D, "img", f"{r['id']}_mini.jpg")], os.path.join(D, "img", "fotogramas_contraste.jpg"))
    json.dump({"channel": ch, "videos": recs, "measured_at": datetime.date.today().isoformat()},
              open(os.path.join(D, "data.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_summary(D, ch, recs)
    if not a.keep_media:
        for f in os.listdir(os.path.join(D, "media")):
            os.remove(os.path.join(D, "media", f))
    log("Listo: resumen.md, data.json e imágenes en img/")


def write_summary(D, ch, recs):
    L = [f"# Resumen medido — {ch.get('channel', '')} {ch.get('handle', '')}",
         f"Suscriptores {fmt_n(ch.get('followers'))} · largos {ch.get('n_long')} · Shorts {ch.get('n_shorts')} · "
         f"promedio {fmt_n(ch.get('avg_views'))} · mediana {fmt_n(ch.get('median_views'))} · duración prom. {ch.get('avg_dur_min')} min", "",
         "## Tabla por video",
         "| Video | Vistas | Likes% | Fecha | Dur | Idioma/pistas | wps | gancho/resto | pal/frase | 2ªp/1000 | cifras | preg | s/corte (total·min1·medio·final) | LUFS · LRA · silencios |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in recs:
        if "error" in r:
            L.append(f"| {r['label']} | ERROR: {r['error'][:80]} |"); continue
        lk = f"{r['likes'] / r['views'] * 100:.1f}" if r.get("likes") and r.get("views") else "n/d"
        L.append(f"| {r['label']} {r['title']} | {fmt_n(r['views'])} | {lk} | {r['date']} | {mmss(r['dur'])} | {r['lang']}/{r['audio_tracks']} | "
                 f"{r.get('wps')} | {r.get('hook_wps')}/{r.get('rest_wps')} | {r.get('words_per_sentence')} | {r.get('second_person_per_1000')} | "
                 f"{r.get('numbers')} | {r.get('questions')} | {r['s_per_cut']}·{r['s_per_cut_min1']}·{r['s_per_cut_middle']}·{r['s_per_cut_last2']} | "
                 f"{r['lufs']} · {r['lra']} · {r['silences']} |")
    for r in recs:
        if "error" in r:
            continue
        L += ["", f"## {r['label']} — {r['title']} ({r['id']})",
              f"Subtítulos: {r['caption_track'] or 'NO DISPONIBLES'} · capítulos: {', '.join(r['chapters']) or 'no'}"
              + (f" · FALTA MEDICIÓN: {r['media_error']}" if r.get("media_error") else ""),
              f"Re-ganchos: {r.get('rehooks')}",
              f"Niveles: {' | '.join(x[:60] for x in r.get('levels', [])) or 'ninguno'}",
              f"CTA: {' | '.join(r.get('cta', [])) or 'ninguno'} · Sponsor: {' | '.join(r.get('sponsor', [])) or 'ninguno'}",
              f"GANCHO: {r.get('hook', '')}",
              f"CIERRE: …{r.get('ending', '')}",
              f"Tags: {', '.join(r['tags'][:16]) or 'no disponible'}",
              f"Música (descripción): {(r['music_credits'] or 'no figura').replace(chr(10), ' / ')[:250]}",
              "Comentarios top (sin usuarios): " + " ‖ ".join(f"[{c['likes']}] {c['text'][:160]}" for c in r["comments"][:12])]
    L += ["", "## Imágenes para mirar", "- img/miniaturas.jpg", "- img/fotogramas_top_*.jpg (8 fotogramas por video, 3 videos por imagen)",
          "- img/fotogramas_contraste.jpg", "- img/<id>_hook.jpg (secuencia de 6 s del gancho, opcional)"]
    open(os.path.join(D, "resumen.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")


def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd", required=True)
    l = s.add_parser("list"); l.add_argument("channel"); l.add_argument("--dir", required=True)
    l.add_argument("--type", default="long", choices=["long", "shorts", "both"])
    l.add_argument("--months", type=int, default=4, help="ventana de videos recientes para el estilo (meses)")
    r = s.add_parser("run"); r.add_argument("--dir", required=True); r.add_argument("--top", required=True)
    r.add_argument("--contrast"); r.add_argument("--keep-media", action="store_true")
    r.add_argument("--force", action="store_true", help="volver a medir todo aunque ya exista data.json")
    s.add_parser("check")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "check":
        return cmd_check(a)
    if yt_dlp is None:
        sys.exit("Falta yt-dlp. Corré: python -m pip install --user -U yt-dlp")
    cmd_list(a) if a.cmd == "list" else cmd_run(a)


if __name__ == "__main__":
    main()
