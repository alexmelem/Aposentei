# iter446: verificação estática de caminhos (router.push/replace/navigate, href, id: "/...") contra os arquivos de rota do expo-router
import os, re, glob

APP = "/app/frontend/app"
SRC = ["/app/frontend/app", "/app/frontend/src"]


def rotas():
    out = []
    for f in glob.glob(f"{APP}/**/*.tsx", recursive=True):
        rel = os.path.relpath(f, APP)[:-4]
        if os.path.basename(rel).startswith("_") or rel.startswith("+"):
            continue
        parts = [p for p in rel.split("/") if not (p.startswith("(") and p.endswith(")"))]
        if parts and parts[-1] == "index":
            parts = parts[:-1]
        out.append(parts)
    return out


R = rotas()


def existe(path):
    p = path.split("?")[0].split("#")[0].strip("/")
    segs = [s for s in p.split("/") if s and not (s.startswith("(") and s.endswith(")"))]
    if segs and segs[-1] == "index":
        segs = segs[:-1]
    for r in R:
        if len(r) != len(segs):
            continue
        if all(a == b or (a.startswith("[") and a.endswith("]")) or "${" in b for a, b in zip(r, segs)):
            return True
    return False


PAT = re.compile(r"""(?:router\.(?:push|replace|navigate)\(\s*|href=\{?\s*|pathname:\s*|\bid:\s*|\brota:\s*|\[\s*)[`"'](/[A-Za-z0-9_\-\[\]\(\)/${}.?=&]*)[`"']""")
ruins = set()
vistos = set()
for base in SRC:
    for f in glob.glob(f"{base}/**/*.tsx", recursive=True) + glob.glob(f"{base}/**/*.ts", recursive=True):
        txt = open(f, encoding="utf-8").read()
        for m in PAT.finditer(txt):
            p = m.group(1)
            vistos.add(p)
            if p.startswith("/api") or p.startswith("/office") or p.startswith("/folha/empresas") or p == "/":
                continue
            if not existe(p):
                ruins.add((os.path.relpath(f, "/app/frontend"), p))
for f, p in sorted(ruins):
    print(f"{f}: {p}")
print("caminhos verificados", len(vistos), "| total suspeitos", len(ruins))
