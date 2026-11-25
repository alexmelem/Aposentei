import asyncio, os, subprocess
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg
from dotenv import dotenv_values
from emergentintegrations.llm.openai import OpenAITextToSpeech

OUT = "/tmp/vid"
W, H = 720, 1280
BLUE, YEL, WHITE, DARK = (31, 95, 214), (252, 196, 37), (255, 255, 255), (17, 17, 24)
FB = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
FR = "/usr/share/fonts/truetype/freefont/FreeSans.ttf"


def font(p, s):
    return ImageFont.truetype(p, s)


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    return lines


def card(name, title, items, bg=BLUE, fg=WHITE, accent=YEL):
    im = Image.new("RGB", (W, H), bg); d = ImageDraw.Draw(im)
    y = 170
    for ln in wrap(d, title, font(FB, 62), W - 100):
        d.text((W // 2, y), ln, font=font(FB, 62), fill=accent, anchor="mm"); y += 80
    y += 50
    for it in items:
        for i, ln in enumerate(wrap(d, it, font(FR, 40), W - 150)):
            if i == 0:
                d.ellipse((50, y - 12, 74, y + 12), fill=accent)
            d.text((100, y), ln, font=font(FR, 40), fill=fg, anchor="lm"); y += 54
        y += 28
    d.text((W // 2, H - 110), "Aposentei!", font=font(FB, 52), fill=accent, anchor="mm")
    im.save(f"{OUT}/{name}.png")


def phone(name, src, caption):
    im = Image.new("RGB", (W, H), BLUE); d = ImageDraw.Draw(im)
    for i, ln in enumerate(wrap(d, caption, font(FB, 46), W - 80)):
        d.text((W // 2, 90 + i * 58), ln, font=font(FB, 46), fill=YEL, anchor="mm")
    sh = Image.open(src).convert("RGB")
    sh = sh.resize((560, int(560 * sh.height / sh.width)))
    sh = sh.crop((0, 0, 560, min(sh.height, 1000)))
    frame = Image.new("RGB", (sh.width + 24, sh.height + 24), DARK)
    frame.paste(sh, (12, 12))
    im.paste(frame, ((W - frame.width) // 2, 220))
    im.save(f"{OUT}/{name}.png")


SLIDES = [
    ("c1", 4.5), ("p1", 5), ("c2", 6), ("c3", 6.5), ("p2", 4), ("c4", 4),
]
NARRATION = ("Aposentei! Escolha como quer a ajuda para o seu benefício do INSS. "
             "Na Equipe de Suporte Administrativo, nossa equipe organiza seus documentos, confere tudo e faz o seu pedido no INSS, com acompanhamento pelo app. "
             "No Plano Jurídico, você tem advogado com OAB, chat sempre aberto por texto e áudio, recurso e ação na Justiça se o INSS negar. "
             "E o melhor: hoje você não paga nada. Só paga se o benefício sair. "
             "Toque no plano e comece agora.")


async def main():
    card("c1", "Qual plano é o seu?", ["Hoje você paga R$ 0", "Só paga se o benefício sair", "Tudo pelo celular"])
    phone("p1", f"{OUT}/s1_home.png", "Acompanhe tudo pelo app")
    card("c2", "Equipe de Suporte Administrativo", ["Organiza seus documentos", "Confere tudo antes de enviar", "Faz o pedido no INSS por você", "Acompanha até a resposta"])
    card("c3", "Plano Jurídico", ["Advogado com OAB", "Chat sempre aberto: texto e áudio", "Recurso se o INSS negar", "Ação na Justiça quando precisar"], bg=DARK)
    phone("p2", f"{OUT}/s2.png", "Compare e escolha em 1 toque")
    card("c4", "Comece agora", ["Toque no plano", "Aceite os termos", "Pronto: a gente cuida do resto"], bg=BLUE)
    key = dotenv_values("/app/backend/.env").get("EMERGENT_LLM_KEY")
    audio = await OpenAITextToSpeech(api_key=key).generate_speech(text=NARRATION, model="tts-1-hd", voice="nova", speed=1.1)
    open(f"{OUT}/voice.mp3", "wb").write(audio)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    with open(f"{OUT}/list.txt", "w") as f:
        for n, dur in SLIDES:
            f.write(f"file '{OUT}/{n}.png'\nduration {dur}\n")
        f.write(f"file '{OUT}/{SLIDES[-1][0]}.png'\n")
    subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", f"{OUT}/list.txt", "-i", f"{OUT}/voice.mp3",
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-c:a", "aac", "-b:a", "128k",
                    "-t", "30", "-movflags", "+faststart", "/app/backend/media/aposentei_planos_30s.mp4"], check=True, capture_output=True)
    subprocess.run([ff, "-y", "-i", f"{OUT}/c1.png", "-vf", "scale=540:-1", "/app/backend/media/planos_poster.jpg"], check=True, capture_output=True)

asyncio.run(main())
