"""Gera o vídeo comercial vertical (1080x1920, ~30s, com narração) do Aposentei!.
Uso: cd /app/backend && python scripts/make_ad.py  ->  media/aposentei_comercial_30s.mp4"""
import asyncio
import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv
from emergentintegrations.llm.openai import OpenAITextToSpeech
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
IMG = ROOT / "static" / "landing"
OUT = ROOT / "media"
TMP = Path("/tmp/ad_build")
TMP.mkdir(exist_ok=True)

NARRATION = ("Será que você tem direito a um benefício do INSS? "
             "No Aposentei!, a análise é grátis e leva dois minutos. "
             "Você envia os documentos pela câmera, agenda consulta médica para o laudo e conta com a nossa equipe e advogados. "
             "E só paga depois que o benefício sair e você começar a receber. "
             "Comece agora pelo site. O app chega às lojas em janeiro de dois mil e vinte e sete. "
             "Aposentei! Seu direito, simples.")

# (título, subtítulo, imagem do app ou None, peso de duração)
SCENES = [
    ("Você tem direito a um benefício do INSS?", "Auxílio-doença • BPC • Pensão • Salário-maternidade • Aposentadorias", None, 1.0),
    ("Análise grátis em 2 minutos", "Perguntas simples de Sim ou Não", "analise.jpg", 1.25),
    ("Documentos pela câmera", "Consulta médica para o laudo • Equipe e advogados ao seu lado", "documentos.jpg", 1.5),
    ("Você só paga depois de receber", "Se o INSS negar, você não paga nada", "financeiro.jpg", 1.25),
    ("Comece agora pelo site", "App na Google Play e na App Store a partir de janeiro de 2027", "inicio.jpg", 1.4),
    ("Aposentei!", "Seu direito, simples.", None, 0.9),
]

CSS = """
*{margin:0;box-sizing:border-box}body{width:1080px;height:1920px;font-family:'Noto Sans','DejaVu Sans',sans-serif;
background:linear-gradient(170deg,#1F5FD6 0%,#1546A8 60%,#0E2F73 100%);color:#fff;display:flex;flex-direction:column;align-items:center;padding:120px 80px}
.logo{display:flex;align-items:center;gap:22px;font-size:64px;font-weight:900}.logo img{width:110px;height:110px;border-radius:26px}
.logo i{color:#FFC928;font-style:normal}
h1{font-size:96px;line-height:1.08;font-weight:900;text-align:center;margin-top:70px}
p{font-size:48px;line-height:1.3;text-align:center;margin-top:36px;color:#FFF4CC;font-weight:700}
.phone{margin-top:70px;width:560px;height:1120px;border-radius:64px;border:18px solid #0B1220;overflow:hidden;box-shadow:0 40px 80px rgba(0,0,0,.45);background:#fff}
.phone img{width:100%;height:100%;object-fit:cover;object-position:top}
.big{flex:1;display:flex;flex-direction:column;justify-content:center;align-items:center}
.badge{margin-top:60px;background:#FFC928;color:#111318;font-size:50px;font-weight:900;padding:30px 50px;border-radius:999px}
.url{margin-top:50px;font-size:40px;color:#fff;opacity:.9;font-weight:700}
"""


def _uri(name):
    import base64
    mime = "image/png" if name.endswith(".png") else "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode((IMG / name).read_bytes()).decode()


def scene_html(title, sub, img, last):
    logo = f"<div class='logo'><img src='{_uri('logo.png')}'><span>Aposent<i>ei!</i></span></div>"
    if img:
        body = f"{logo}<h1>{title}</h1><p>{sub}</p><div class='phone'><img src='{_uri(img)}'></div>"
    else:
        extra = "<div class='badge'>Só paga se o benefício sair</div><div class='url'>Use agora pelo site • App em janeiro de 2027</div>" if last else ""
        body = f"<div class='big'>{logo.replace('110px', '220px')}<h1>{title}</h1><p>{sub}</p>{extra}</div>"
    return f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


async def main():
    import re as _re
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
    if not (TMP / "voz.mp3").exists():
        tts = OpenAITextToSpeech(api_key=os.getenv("EMERGENT_LLM_KEY"))
        audio = await tts.generate_speech(text=NARRATION, model="gpt-4o-mini-tts", voice="coral", response_format="mp3",
                                          instructions="Locução comercial em português do Brasil, calorosa, confiante e acolhedora, "
                                                       "ritmo animado e um pouco rápido, como anúncio de 30 segundos, mas bem claro.")
        (TMP / "voz.mp3").write_bytes(audio)
    info = subprocess.run([FF, "-i", str(TMP / "voz.mp3")], capture_output=True, text=True).stderr
    h, m, s = _re.search(r"Duration: (\d+):(\d+):([\d.]+)", info).groups()
    TEMPO = 1.15  # acelera um pouco a locução para caber em ~30s
    dur = (int(h) * 3600 + int(m) * 60 + float(s)) / TEMPO
    total = max(dur + 0.9, 20.0)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1080, "height": 1920})
        for i, (t, s, img, _) in enumerate(SCENES):
            await pg.set_content(scene_html(t, s, img, i == len(SCENES) - 1))
            await pg.wait_for_timeout(400)
            await pg.screenshot(path=str(TMP / f"s{i}.png"))
        await b.close()
    w = sum(s[3] for s in SCENES)
    fade = 0.5
    durs = [total * s[3] / w + (fade if i < len(SCENES) - 1 else 0) for i, s in enumerate(SCENES)]
    inputs, filt = [], []
    for i, d in enumerate(durs):
        inputs += ["-loop", "1", "-t", f"{d:.2f}", "-i", str(TMP / f"s{i}.png")]
        frames = int(d * 30)
        filt.append(f"[{i}:v]scale=1188:2112,zoompan=z='min(zoom+0.0006,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,setsar=1[v{i}]")
    off, last = 0.0, "v0"
    for i in range(1, len(durs)):
        off += durs[i - 1] - fade
        filt.append(f"[{last}][v{i}]xfade=transition=fade:duration={fade}:offset={off:.2f}[x{i}]")
        last = f"x{i}"
    n = len(durs)
    filt.append(f"[{n}:a]atempo={TEMPO},adelay=500|500,apad,atrim=0:{total:.2f}[a]")
    OUT.mkdir(exist_ok=True)
    out = OUT / "aposentei_comercial_30s.mp4"
    cmd = [FF, "-y", *inputs, "-i", str(TMP / "voz.mp3"), "-filter_complex", ";".join(filt), "-map", f"[{last}]", "-map", "[a]",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "23", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.2f}", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True, capture_output=True)
    print("ok", out, f"{total:.1f}s", f"narração {dur:.1f}s")


asyncio.run(main())
