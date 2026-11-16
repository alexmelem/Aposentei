"""Renderiza ícone, ícone adaptativo, splash, favicon e logo-mark a partir da marca (mesma geometria do LogoMark.tsx)."""
from PIL import Image, ImageDraw

Y, K = (255, 201, 40, 255), (17, 19, 24, 255)
OUT = "/app/frontend/assets/images/"
SS = 4  # supersampling para bordas suaves


def mark(px: int) -> Image.Image:
    s = px * SS / 100
    im = Image.new("RGBA", (px * SS, px * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([3 * s, 13 * s, 87 * s, 97 * s], 24 * s, fill=K)
    d.rounded_rectangle([11 * s, 5 * s, 95 * s, 89 * s], 24 * s, fill=K)
    d.rounded_rectangle([13.5 * s, 7.5 * s, 92.5 * s, 86.5 * s], 21.5 * s, fill=Y)
    pts = [(33 * s, 48 * s), (46.5 * s, 61.5 * s), (73 * s, 35 * s)]
    w = int(9.5 * s)
    d.line(pts, fill=K, width=w, joint="curve")
    for x, y in (pts[0], pts[2]):
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=K)
    return im.resize((px, px), Image.LANCZOS)


def on_canvas(size: int, mark_px: int, bg) -> Image.Image:
    c = Image.new("RGBA", (size, size), bg)
    m = mark(mark_px)
    o = (size - mark_px) // 2
    c.alpha_composite(m, (o, o))
    return c


W = (255, 255, 255, 255)
on_canvas(1024, 760, W).convert("RGB").save(OUT + "icon.png")
on_canvas(1024, 560, (0, 0, 0, 0)).save(OUT + "adaptive-icon.png")
on_canvas(1024, 520, (0, 0, 0, 0)).save(OUT + "splash-image.png")
on_canvas(196, 180, (0, 0, 0, 0)).save(OUT + "favicon.png")
mark(512).save(OUT + "logo-mark.png")
print("ok")
