"""Gera os ícones do Aposentei! com o símbolo desenhado em vetor (sem distorção): quadrado amarelo com contorno,
sombra deslocada com o mesmo formato e o "check" com pontas arredondadas. Uso: python3 scripts/gerar_icones.py"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

AMARELO, PRETO, AZUL, BRANCO = (255, 201, 40, 255), (19, 20, 24, 255), (31, 95, 214, 255), (255, 255, 255, 255)
FONTE = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
DIR = Path(__file__).resolve().parent.parent / "assets" / "images"
SS = 4  # supersampling: desenha 4x maior e reduz, bordas lisas


def simbolo(lado: int) -> Image.Image:
    n = lado * SS
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = n / 1000
    q, off, borda, raio = 720 * u, 110 * u, 42 * u, 170 * u
    x0, y0 = (1000 * u - q - off) / 2 + off, (1000 * u - q - off) / 2
    passos = 60  # sombra "extrudada": o mesmo quadrado arrastado até o deslocamento, sem recortes nas quinas
    for i in range(passos + 1):
        t = off * i / passos
        d.rounded_rectangle((x0 - t, y0 + t, x0 - t + q, y0 + t + q), radius=raio, fill=PRETO)
    d.rounded_rectangle((x0 + borda, y0 + borda, x0 + q - borda, y0 + q - borda), radius=raio - borda, fill=AMARELO)
    w = q * 0.115
    pts = [(x0 + q * 0.26, y0 + q * 0.53), (x0 + q * 0.43, y0 + q * 0.70), (x0 + q * 0.75, y0 + q * 0.37)]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):  # traço com pontas redondas: círculos ao longo do caminho
        k = int(max(abs(bx - ax), abs(by - ay)) / 2) + 1
        for i in range(k + 1):
            x, y = ax + (bx - ax) * i / k, ay + (by - ay) * i / k
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=PRETO)
    return im.resize((lado, lado), Image.LANCZOS)


def com_texto(fundo, cor_texto, cor_ei, lado=1024, tam_simbolo=600, y_simbolo=90, y_texto=690, tam_fonte=170):
    n = lado * SS
    im = Image.new("RGBA", (n, n), fundo)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONTE, tam_fonte * SS)
    a, b = "Aposent", "ei!"
    wa, wb = d.textlength(a, font=f), d.textlength(b, font=f)
    x = (n - wa - wb) / 2
    d.text((x, y_texto * SS), a, font=f, fill=cor_texto)
    d.text((x + wa, y_texto * SS), b, font=f, fill=cor_ei)
    im = im.resize((lado, lado), Image.LANCZOS)
    s = simbolo(tam_simbolo)
    im.alpha_composite(s, ((lado - tam_simbolo) // 2, y_simbolo))
    return im


def main():
    simbolo(512).save(DIR / "logo-mark.png")
    simbolo(196).save(DIR / "favicon.png")
    com_texto(AZUL, BRANCO, AMARELO).convert("RGB").save(DIR / "icon.png")  # iOS: sem transparência
    com_texto((0, 0, 0, 0), PRETO, AZUL).save(DIR / "splash-image.png")
    # Android adaptativo: só o símbolo, dentro da área segura (66%); o fundo azul vem do app.json
    ad = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    s = simbolo(600)
    ad.alpha_composite(s, (212, 212))
    ad.save(DIR / "adaptive-icon.png")


if __name__ == "__main__":
    main()
