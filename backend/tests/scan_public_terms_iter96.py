# Varredura auxiliar (não pytest): imprime trechos com termos sensíveis nas páginas públicas
import re, requests
BASE = [l.split('=', 1)[1].strip() for l in open('/app/frontend/.env') if l.startswith('EXPO_PUBLIC_BACKEND_URL')][0].rstrip('/') + "/api"
TERMS = r"(planos?\b|conveniad|aprovad|recomend|indicamos|nossa equipe|nossos advogados|nossos m[eé]dicos|retroativ|honor[aá]ri|percentual|\d+ ?%|mensalidade|suporte|apoio)"
for p in ("conheca", "termos", "privacidade", "isencao"):
    html = requests.get(f"{BASE}/{p}", timeout=30).text
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)))
    print(f"===== {p} ({len(t)} chars)")
    for m in re.finditer(r".{0,70}" + TERMS + r".{0,50}", t, flags=re.I):
        print("  -", m.group(0).strip())
