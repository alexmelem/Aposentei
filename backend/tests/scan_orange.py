# Scans frontend source for hardcoded orange/terracotta colors (theme migration check)
import re, os, colorsys
ROOTS = ["/app/frontend/app", "/app/frontend/src"]
pat = re.compile(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b")
rgba = re.compile(r"rgba?\((\d+),\s*(\d+),\s*(\d+)")
for root in ROOTS:
    for d, _, fs in os.walk(root):
        for f in fs:
            if not f.endswith((".ts", ".tsx")):
                continue
            p = os.path.join(d, f)
            for n, line in enumerate(open(p, encoding="utf-8"), 1):
                cands = []
                for m in pat.finditer(line):
                    h = m.group(1)
                    if len(h) == 3:
                        h = "".join(c * 2 for c in h)
                    cands.append((m.group(0), tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))))
                for m in rgba.finditer(line):
                    cands.append((m.group(0), tuple(int(x) for x in m.groups())))
                for raw, (r, g, b) in cands:
                    hh, ll, ss = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
                    deg = hh * 360
                    if 8 <= deg <= 40 and ss > 0.35 and 0.25 < ll < 0.95:
                        print(f"{p}:{n}: {raw} hue={deg:.0f} :: {line.strip()[:140]}")
