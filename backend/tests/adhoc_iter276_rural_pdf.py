# Iter276 adhoc: autodeclaração rural confirma rural; trecho da seção de cenários no PDF/parecer; regras com professor confirmado.
import io, time, sys
sys.path.insert(0, "/app/backend/tests")
from test_iter276_prova_cenarios import _setup, _cleanup, _quadro, _upload, _pdf, DEC, API, db  # noqa: E402
from pypdf import PdfReader  # noqa: E402

d = _setup("r")
try:
    rur = _pdf(["AUTODECLARACAO DO SEGURADO ESPECIAL - RURAL", "Eu, TEST It276, declaro que exerci atividade rural em regime de economia familiar,",
                "como agricultor, no Sitio TEST, municipio de Teste/MG, no periodo de 01/01/1990 a 30/06/2005, sem empregados."])
    _upload(d, "TEST_rural.pdf", rur, "autodeclaracao_rural")
    _upload(d, "TEST_dec.pdf", _pdf(DEC), "declaracao_magisterio")
    for _ in range(20):
        q = _quadro(d); ps = q["quadro"]["periodos"]
        if all(p["origem"] == "documento" for p in ps):
            break
        time.sleep(5)
    print("periodos", [(p["tipo"], p["origem"], p.get("confirmado"), p["motivo"]) for p in ps])
    print("totais", [(t["rotulo"], t["simples"]) for t in q["quadro"]["totais"]])
    print("cenarios", [(c.get("rotulo"), c.get("situacao")) for c in q.get("cenarios") or []])
    rg = d["s"].get(f"{API}/conference/{d['cid']}/regras", timeout=60).json()
    s = str(rg); i = s.find("Tempo de contribuição: tem")
    print("regras tempo:", s[i:i + 60])
    for path in ("pdf", "parecer"):
        r = d["s"].get(f"{API}/conference/{d['cid']}/{path}", timeout=180)
        print(path, r.status_code, r.headers.get("content-type"), len(r.content))
        if "pdf" in (r.headers.get("content-type") or ""):
            txt = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
            j = txt.find("Com e sem cada tipo")
            print("  trecho:", txt[j:j + 700].replace("\n", " | ") if j >= 0 else "AUSENTE", "| <b> cru:", "<b>" in txt)
            k = txt.find("Tempo de contribuição: tem"); print("  pdf tempo:", txt[k:k + 50] if k >= 0 else "n/a")
finally:
    _cleanup(d)
