# -*- coding: utf-8 -*-
"""Novela curta em vídeo: personagens fixos, legenda, tela final com a identificação do sócio.

    python MARKETING/NOVELA/novela.py validar  <episodio>              regras de duração, fala e publicidade
    python MARKETING/NOVELA/novela.py imagens  <episodio>              desenha as cenas (Codex) ou usa as que já estão na pasta
    python MARKETING/NOVELA/novela.py custo    <episodio>              orçamento no HeyGen; não gera nada
    python MARKETING/NOVELA/novela.py clipes   <episodio> --ok-custo   anima e dá voz. GASTA da carteira: só com o ok de um sócio
    python MARKETING/NOVELA/novela.py montar   <episodio>              legenda, etiqueta, velocidade, logo e tela final
    python MARKETING/NOVELA/novela.py conferir <episodio>              transcreve as falas para comparar com o roteiro

A série (personagens, estilo, cores, fecho) fica em serie.json, copiado de serie.exemplo.json.
Cada episódio fica em episodios/<nome>/episodio.json. Sem Codex: pôr as imagens em episodios/<nome>/imagens/cena_01.png.
"""
import base64, io, json, os, re, shutil, subprocess, sys, time, unicodedata, urllib.error, urllib.request, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PROJETO = RAIZ.parents[1]
sys.path.insert(0, str(PROJETO / "SISTEMA" / "backend"))
from app.juridico import equipe as EQ  # noqa: E402
from app.marketing import oab, qualidade  # noqa: E402

EPS = RAIZ / "episodios"
SERIE = next((p for p in (RAIZ / "serie.json", RAIZ / "serie.exemplo.json") if p.exists()))
CFG = json.loads(SERIE.read_text(encoding="utf-8"))
FICHA = RAIZ / CFG["ficha"]
LOGO = PROJETO / CFG["logo"]
FONTE = "C\\:/Windows/Fonts/ariblk.ttf" if os.name == "nt" else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONTE2 = "C\\:/Windows/Fonts/arialbd.ttf" if os.name == "nt" else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FPS, VEL = 30, CFG["velocidade"]
COR = {k: v.replace("#", "0x") for k, v in CFG["cores"].items()}
VOZ = {k: v["voz"] for k, v in CFG["personagens"].items()}
ESTILO_IMG = (CFG["estilo_imagem"] + " Vertical 9:16 frame, keep the bottom third calm and uncluttered for subtitles, no text, letters, "
              "logos or signs anywhere. Characters: " + "; ".join("%s (%s)" % (v["nome"], v["aparencia"])
                                                                  for v in CFG["personagens"].values()) + ". SCENE: ")
ESTILO_VID = ("Exactly matching the first frame: same characters, faces, clothes and colors. Subtle natural character animation, accurate "
              "lip sync for whoever speaks. All speech in Brazilian Portuguese with a natural Brazilian accent, spoken naturally like real "
              "people, not like announcers. No music. No text, captions or logos on screen. ")


def ep_dir(slug):
    d = EPS / slug
    if not (d / "episodio.json").exists():
        sys.exit(f"Não achei {d/'episodio.json'}")
    return d


def carregar(slug):
    d = ep_dir(slug)
    ep = json.loads((d / "episodio.json").read_text(encoding="utf-8"))
    cenas = list(ep["cenas"])
    if not any(c.get("fecho") for c in cenas):
        cenas.append(dict(CFG["fecho"], fecho=True))
    for i, c in enumerate(cenas, 1):
        c["n"] = i
    ep["cenas"] = cenas
    return d, ep


def sem_acento(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(ch) != "Mn")


def heygen_key():
    k = os.environ.get("HEYGEN_API_KEY")
    for env in (PROJETO / "config" / ".env",):
        if not k and env.exists():
            for l in env.read_text(encoding="utf-8", errors="ignore").splitlines():
                if l.startswith("HEYGEN_API_KEY="):
                    k = l.split("=", 1)[1].strip().strip('"')
    if not k:
        sys.exit("Falta HEYGEN_API_KEY no config/.env.")
    return k


def api(metodo, caminho, corpo=None, idem=None):
    h = {"X-Api-Key": heygen_key(), "Content-Type": "application/json"}
    if idem:
        h["Idempotency-Key"] = idem
    req = urllib.request.Request("https://api.heygen.com" + caminho, method=metodo, headers=h,
                                 data=json.dumps(corpo).encode() if corpo is not None else None)
    try:
        return json.loads(urllib.request.urlopen(req, timeout=180).read().decode())
    except urllib.error.HTTPError as e:
        return {"erro": e.code, "detalhe": e.read().decode()[:600]}


# ---------------------------------------------------------------- validar
def validar(slug):
    d, ep = carregar(slug)
    problemas, avisos = [], []
    total = sum(c.get("duracao", 6) for c in ep["cenas"]) / VEL + 4.5
    if not 18 <= total <= 32:
        problemas.append(f"duração final estimada {total:.0f}s (alvo 20 a 30 s)")
    for c in ep["cenas"]:
        if c.get("quem") not in VOZ:
            problemas.append(f"cena {c['n']}: quem='{c.get('quem')}' (use {', '.join(VOZ)})")
        for campo in ("fala", "imagem"):
            if not c.get(campo):
                problemas.append(f"cena {c['n']}: falta '{campo}'")
        texto = ". ".join(str(c.get(k, "")) for k in ("fala", "legenda", "etiqueta") if c.get(k))
        for p in oab.revisar(texto)["pontos"] + qualidade.conferir(texto, "", "video", "instagram"):
            (problemas if p["gravidade"] == oab.BLOQUEIA else avisos).append(f"cena {c['n']}: {p['motivo']} {p['trecho']}".strip())
        if c.get("duracao", 6) < 5:
            problemas.append(f"cena {c['n']}: duracao {c.get('duracao')}s (o HeyGen exige no mínimo 5 s)")
        if len(c.get("fala", "").split()) / max(c.get("duracao", 6), 1) > 2.8:
            problemas.append(f"cena {c['n']}: fala longa demais para {c.get('duracao')}s (máx ~2,5 palavras/s)")
    if not ep.get("copy_validada"):
        problemas.append("falta 'copy_validada': quem conferiu a parte jurídica das falas e quando")
    if ep.get("socio") not in EQ.PESSOAS or not EQ.PESSOAS[ep["socio"]].get("oab"):
        problemas.append("'socio' precisa ser um sócio com número da OAB no cadastro da equipe (sai na tela final)")
    print(json.dumps({"episodio": slug, "cenas": len(ep["cenas"]), "duracao_estimada_s": round(total, 1),
                      "problemas": problemas, "avisos": avisos, "ok": not problemas}, ensure_ascii=False, indent=1))
    return not problemas


# ---------------------------------------------------------------- imagens (Codex)
def _codex_img(args):
    d, c = args
    out = d / "imagens"; (out / "logs").mkdir(parents=True, exist_ok=True)
    alvo = out / f"cena_{c['n']:02d}.png"
    if alvo.exists():
        return f"cena {c['n']}: já existe"
    if c.get("reusar_imagem"):
        src = out / f"cena_{int(c['reusar_imagem']):02d}.png"
        if src.exists():
            alvo.write_bytes(src.read_bytes()); return f"cena {c['n']}: reaproveitou a {c['reusar_imagem']}"
    prompt = (f"Use your built-in image_gen tool to generate exactly one raster image for the prompt below. Do not edit any file. "
              f"Do not ask questions. No SVG, no HTML, no placeholder.\nReference images (pass them to image_gen as referenced_image_paths): "
              f"{FICHA.resolve()}\nThe reference is the APPROVED character sheet: keep each character's face, hair, clothes, proportions and "
              f"colors exactly as in it. Vertical 9:16. No text anywhere.\nWhen done, reply with exactly these two lines:\n"
              f"ASSET_NAME: <kebab-case-name>\nIMAGE_PATH: <absolute path of the generated image>\n\nImage prompt:\n{ESTILO_IMG}{c['imagem']}")
    if not shutil.which("codex"):
        return f"cena {c['n']}: sem Codex aqui. Coloque a imagem em {alvo}"
    txt = out / "logs" / f"{c['n']}.txt"
    with open(out / "logs" / f"{c['n']}.log", "w", encoding="utf-8") as log:
        # o pedido vai pelo stdin ("-"): no Windows o codex é um .cmd e a quebra de linha cortava o argumento
        subprocess.run(["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write", "-C", str(out),
                        "--output-last-message", str(txt), "-"], input=prompt, text=True, encoding="utf-8",
                       stdout=log, stderr=log, shell=(os.name == "nt"))
    m = re.search(r"IMAGE_PATH:\s*(.+)", txt.read_text(encoding="utf-8", errors="ignore") if txt.exists() else "")
    if m and Path(m.group(1).strip()).exists():
        alvo.write_bytes(Path(m.group(1).strip()).read_bytes())
        return f"cena {c['n']}: ok"
    return f"cena {c['n']}: FALHOU (ver imagens/logs/{c['n']}.log)"


def imagens(slug):
    d, ep = carregar(slug)
    fila = [(d, c) for c in ep["cenas"] if not c.get("reusar_imagem")]
    with ThreadPoolExecutor(3) as ex:          # Codex: no máximo 3 ao mesmo tempo
        for r in ex.map(_codex_img, fila):
            print(r)
    for c in ep["cenas"]:
        if c.get("reusar_imagem"):
            print(_codex_img((d, c)))
    final = d / "imagens" / "final"; final.mkdir(exist_ok=True)
    for c in ep["cenas"]:
        src = d / "imagens" / f"cena_{c['n']:02d}.png"
        if src.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf",
                            "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920",
                            str(final / src.name)], check=True)
    folha(d, "imagens/final", "folha_imagens.png")


# ---------------------------------------------------------------- clipes (HeyGen)
def _corpo(d, c):
    from PIL import Image
    if not (d / "imagens" / "final" / f"cena_{c['n']:02d}.png").exists():
        sys.exit(f"Falta a imagem da cena {c['n']}. Rode 'imagens' antes.")
    im = Image.open(d / "imagens" / "final" / f"cena_{c['n']:02d}.png").convert("RGB")
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=92)
    falante = VOZ[c["quem"]]
    prompt = (f"{ESTILO_VID}{c['imagem']} {falante}: \"{c['fala']}\" {c.get('acao', '')} "
              f"Sound: natural ambience of the place, no music.")
    return {"model": "heygen-video-1", "mode": "image_to_video", "prompt": prompt,
            "image": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()},
            "duration": max(5, int(c.get("duracao", 6))), "resolution": "1080p", "aspect_ratio": "9:16"}


def custo(slug):
    d, ep = carregar(slug)
    total = 0.0
    for c in ep["cenas"]:
        r = api("POST", "/v3/pricing/estimate", {"type": "POST /v3/models/videos", "body": _corpo(d, c)})
        total += float((r.get("data") or {}).get("estimated_cost", 0))
    print(json.dumps({"episodio": slug, "custo_estimado_usd": round(total, 2), "cenas": len(ep["cenas"])}, ensure_ascii=False))
    return total


def clipes(slug, ok_custo=False):
    if not validar(slug):
        sys.exit("Corrija o episodio.json antes de gastar.")
    d, ep = carregar(slug)
    if not ok_custo:
        custo(slug)
        sys.exit("PARADO: rode de novo com --ok-custo depois do ok de um sócio para esse valor.")
    out = d / "clipes"; out.mkdir(exist_ok=True)
    reg_f = out / "registro.json"
    reg = json.loads(reg_f.read_text(encoding="utf-8")) if reg_f.exists() else {}
    for c in ep["cenas"]:
        k = str(c["n"])
        if (out / f"clipe_{c['n']:02d}.mp4").exists() or reg.get(k, {}).get("video_id"):
            continue
        idem = reg.get(k, {}).get("idem") or str(uuid.uuid4())
        reg[k] = {"idem": idem}; reg_f.write_text(json.dumps(reg, indent=1), encoding="utf-8")
        r = api("POST", "/v3/models/videos", _corpo(d, c), idem)
        vid = (r.get("data") or {}).get("video_id")
        print(f"cena {k}: enviada -> {vid or r}")
        if vid:
            reg[k]["video_id"] = vid; reg_f.write_text(json.dumps(reg, indent=1), encoding="utf-8")
    pend = {k: v["video_id"] for k, v in reg.items() if v.get("video_id") and not (out / f"clipe_{int(k):02d}.mp4").exists()}
    t0 = time.time()
    while pend and time.time() - t0 < 3600:
        for k, vid in list(pend.items()):
            dd = api("GET", f"/v3/models/videos/{vid}").get("data") or {}
            if dd.get("status") == "completed":
                urllib.request.urlretrieve(dd["video_url"], out / f"clipe_{int(k):02d}.mp4"); pend.pop(k)
                print(f"cena {k}: pronta")
            elif dd.get("status") in ("failed", "cancelled"):
                print(f"cena {k}: FALHOU {dd.get('failure_message')}")
                reg[k].pop("video_id", None); reg_f.write_text(json.dumps(reg, indent=1), encoding="utf-8"); pend.pop(k)
        if pend:
            time.sleep(15)


# ---------------------------------------------------------------- montar
def _txt(d, nome, conteudo):
    p = d / "_tmp" / nome; p.parent.mkdir(exist_ok=True); p.write_text(conteudo, encoding="utf-8")
    return str(p).replace("\\", "/").replace(":", "\\:")


def _cena_mp4(args):
    d, c = args
    out = d / "_tmp" / f"p{c['n']:02d}.mp4"
    if out.exists():
        return out
    leg = c.get("legenda") or c["fala"]
    maior = max(len(l) for l in leg.splitlines())
    tam = 58 if maior <= 24 else (50 if maior <= 29 else (44 if maior <= 34 else 40))
    y = 1430 if len(leg.splitlines()) >= 3 else 1480
    tag = c.get("etiqueta")
    f = [f"[0:v]setpts=PTS/{VEL},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps={FPS},"
         "drawbox=x=0:y=1380:w=1080:h=360:color=black@0.30:t=fill,"
         f"drawtext=fontfile='{FONTE}':textfile='{_txt(d, f'f{c[chr(110)]}.txt', leg)}':fontsize={tam}:fontcolor=white:"
         f"borderw=6:bordercolor=black@0.9:line_spacing={-int(tam*0.42)}:x=(w-text_w)/2:y={y}:alpha='if(lt(t,0.25),t/0.25,1)'"
         + (f",drawtext=fontfile='{FONTE}':textfile='{_txt(d, f't{c[chr(110)]}.txt', tag)}':"
            f"fontsize={56 if len(tag) <= 24 else (46 if len(tag) <= 30 else 38)}:fontcolor=white:"
            f"box=1:boxcolor={COR['destaque']}:boxborderw=26:x=(w-text_w)/2:y=190" if tag else "") + "[base]",
         "[1:v]scale=420:112:force_original_aspect_ratio=decrease,format=rgba,colorchannelmixer=aa=0.9[logo]",
         "[base][logo]overlay=(W-w)/2:28[v]",
         f"[0:a]atempo={VEL},aresample=48000,aformat=channel_layouts=stereo[a]"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(d / "clipes" / f"clipe_{c['n']:02d}.mp4"), "-i", str(LOGO),
                    "-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-threads", "2", "-c:a", "aac", "-b:a", "192k", str(out)], check=True)
    return out


def montar(slug):
    if not validar(slug):
        sys.exit("Corrija o episodio.json antes de montar.")
    d, ep = carregar(slug)
    faltam = [c["n"] for c in ep["cenas"] if not (d / "clipes" / f"clipe_{c['n']:02d}.mp4").exists()]
    if faltam:
        sys.exit(f"Faltam clipes das cenas {faltam}. Rode 'clipes' antes.")
    with ThreadPoolExecutor(5) as ex:
        partes = list(ex.map(_cena_mp4, [(d, c) for c in ep["cenas"]]))
    fim = d / "_tmp" / "p99.mp4"
    pergunta, socio = ep.get("cta_pergunta") or CFG["cta_pergunta"], EQ.PESSOAS[ep["socio"]]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={COR['fundo']}:s=1080x1920:d=4.5:r={FPS}",
                    "-i", str(LOGO), "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", ";".join([
                        "[1:v]scale=760:420:force_original_aspect_ratio=decrease[lg]",
                        f"[0:v][lg]overlay=(W-w)/2:250,drawbox=x=0:y=0:w=1080:h=14:color={COR['destaque']}:t=fill,"
                        f"drawbox=x=0:y=1906:w=1080:h=14:color={COR['destaque']}:t=fill,"
                        f"drawtext=fontfile='{FONTE}':textfile='{_txt(d, 'e3.txt', pergunta)}':fontsize={58 if len(pergunta) <= 28 else 44}:fontcolor=white:x=(w-text_w)/2:y=880,"
                        f"drawtext=fontfile='{FONTE}':textfile='{_txt(d, 'e4.txt', CFG['cta_botao'])}':fontsize=52:fontcolor=white:box=1:boxcolor={COR['destaque']}:boxborderw=30:x=(w-text_w)/2:y=1010,"
                        f"drawtext=fontfile='{FONTE}':textfile='{_txt(d, 'e1.txt', CFG['nome'])}':fontsize=64:fontcolor=white:x=(w-text_w)/2:y=1240,"
                        f"drawtext=fontfile='{FONTE2}':textfile='{_txt(d, 'e2.txt', CFG['perfil'])}':fontsize=44:fontcolor={COR['texto_suave']}:x=(w-text_w)/2:y=1330,"
                        f"drawtext=fontfile='{FONTE2}':textfile='{_txt(d, 'e5.txt', socio['nome'] + ' · ' + socio['oab'])}':fontsize=34:fontcolor={COR['texto_suave']}:x=(w-text_w)/2:y=1650,"
                        f"drawtext=fontfile='{FONTE2}':textfile='{_txt(d, 'e6.txt', 'Conteúdo informativo')}':fontsize=30:fontcolor={COR['texto_suave']}:x=(w-text_w)/2:y=1705,"
                        "fade=t=in:st=0:d=0.3[v]"]), "-map", "[v]", "-map", "2:a", "-t", "4.5",
                    "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(fim)], check=True)
    lista = d / "_tmp" / "lista.txt"
    lista.write_text("".join(f"file '{p.as_posix()}'\n" for p in partes + [fim]), encoding="utf-8")
    saida = d / f"novela_{slug}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-vf", f"fps={FPS},format=yuv420p",
                    "-c:v", "libx264", "-profile:v", "high", "-level", "4.1", "-preset", "fast", "-crf", "19",
                    "-af", "aresample=async=1:first_pts=0,loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-movflags", "+faststart", str(saida)], check=True)
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(saida)],
                         capture_output=True, text=True).stdout.strip()
    print(f"ok {saida} ({float(dur):.1f}s)")


# ---------------------------------------------------------------- conferir
def folha(d, sub, nome):
    imgs = sorted((d / sub).glob("*.png"))
    if not imgs:
        return
    ins = sum([["-i", str(p)] for p in imgs], [])
    fc = "".join(f"[{i}]scale=270:480[v{i}];" for i in range(len(imgs))) + "".join(f"[v{i}]" for i in range(len(imgs))) + f"hstack={len(imgs)}[o]" \
        if len(imgs) > 1 else "[0]scale=270:480[o]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", fc, "-map", "[o]", str(d / nome)], check=True)
    print(f"folha para revisão: {d / nome}")


def conferir(slug):
    d, ep = carregar(slug)
    import numpy as np
    from faster_whisper import WhisperModel
    m = WhisperModel("small", device="cpu", compute_type="int8")
    rel = []
    for c in ep["cenas"]:
        f = d / "clipes" / f"clipe_{c['n']:02d}.mp4"
        if not f.exists():
            rel.append({"cena": c["n"], "status": "sem clipe"}); continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                             capture_output=True).stdout
        segs, _ = m.transcribe(np.frombuffer(raw, np.int16).astype(np.float32) / 32768, language="pt")
        ouvido = " ".join(s.text.strip() for s in segs)
        a, b = set(re.findall(r"\w+", sem_acento(c["fala"]))), set(re.findall(r"\w+", sem_acento(ouvido)))
        sim = len(a & b) / max(len(a), 1)
        rel.append({"cena": c["n"], "esperado": c["fala"], "ouvido": ouvido, "acerto": round(sim, 2),
                    "status": "ok" if sim >= 0.8 else "REVISAR"})
    print(json.dumps(rel, ensure_ascii=False, indent=1))
    (d / "conferencia.json").write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, slug, ok = sys.argv[1], sys.argv[2], "--ok-custo" in sys.argv
    if cmd == "validar":
        sys.exit(0 if validar(slug) else 1)
    elif cmd == "imagens":
        imagens(slug)
    elif cmd == "custo":
        custo(slug)
    elif cmd == "clipes":
        clipes(slug, ok)
    elif cmd == "montar":
        montar(slug)
    elif cmd == "conferir":
        conferir(slug)
    else:
        sys.exit(__doc__)
